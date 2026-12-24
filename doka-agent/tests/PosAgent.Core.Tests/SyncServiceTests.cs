using System.Net;
using System.Text;
using System.Text.Json;
using FluentAssertions;
using PosAgent.Core.Infrastructure;
using PosAgent.Core.Outbox;
using PosAgent.Core.Scheduling;
using PosAgent.Core.Settings;
using PosAgent.Core.Upload;
using Serilog;

namespace PosAgent.Core.Tests;

public sealed class SyncServiceTests
{
    /// <summary>Отвечает 200 на приём чеков, эхом возвращая posted по каждому GUID.</summary>
    private sealed class RecordingHandler : HttpMessageHandler
    {
        public List<string> ReceiptBodies { get; } = [];

        protected override async Task<HttpResponseMessage> SendAsync(
            HttpRequestMessage request,
            CancellationToken cancellationToken)
        {
            var path = request.RequestUri!.AbsolutePath;

            if (path.EndsWith("/heartbeat", StringComparison.Ordinal))
            {
                return Json($$"""{"server_time":"{{DateTimeOffset.Now:O}}","status":"ok"}""");
            }

            var body = request.Content is null ? string.Empty : await request.Content.ReadAsStringAsync(cancellationToken);
            ReceiptBodies.Add(body);

            using var document = JsonDocument.Parse(body);
            var results = new StringBuilder();
            results.Append("""{"server_time":""").Append(JsonSerializer.Serialize(DateTimeOffset.Now)).Append(",\"batch_id\":\"b\",\"results\":[");

            var first = true;
            foreach (var receipt in document.RootElement.GetProperty("receipts").EnumerateArray())
            {
                if (!first)
                {
                    results.Append(',');
                }

                first = false;
                results.Append("""{"guid":""")
                    .Append(JsonSerializer.Serialize(receipt.GetProperty("guid").GetString()))
                    .Append(""","status":"posted"}""");
            }

            results.Append("]}");
            return Json(results.ToString());
        }

        private static HttpResponseMessage Json(string body) => new(HttpStatusCode.OK)
        {
            Content = new StringContent(body, Encoding.UTF8, "application/json"),
        };
    }

    [Fact]
    public async Task Full_cycle_parses_uploads_and_does_not_repeat()
    {
        var root = Path.Combine(Path.GetTempPath(), "posagent-tests", "sync-" + Guid.NewGuid().ToString("N"));
        var baseDir = Path.Combine(root, "BASE");
        Directory.CreateDirectory(baseDir);

        try
        {
            var source = Path.Combine(AppContext.BaseDirectory, "samples", "cafe_2026-10-27.xml");
            var target = Path.Combine(baseDir, "Обмен_Продаж_360900586761_27.10.2026_17.56.45.xml");
            File.Copy(source, target);
            File.SetLastWriteTimeUtc(target, DateTime.UtcNow.AddMinutes(-10));

            var paths = new AppPaths(root);
            paths.EnsureDirectories();

            var settingsStore = new SettingsStore(paths);
            var settings = settingsStore.Load(out _);
            settings.Connection.BaseUrl = "http://localhost";
            settings.SetApiKey("test-key");
            settings.Source.Folder = baseDir;
            settings.Source.ExpectedDokaOrgId = "915612757914";
            settings.Schedule.RunOnStartup = false;
            settings.Upload.BatchSize = 100;
            settingsStore.Save(settings);

            using var outbox = new OutboxStore(paths.DatabaseFile);
            outbox.Initialize();

            var handler = new RecordingHandler();
            using var api = new PosApiClient(new HttpClient(handler));
            await using var service = new SyncService(
                paths,
                settingsStore,
                outbox,
                api,
                new LoggerConfiguration().CreateLogger());

            await service.RunNowAsync();

            var stats = await outbox.GetStatsAsync();
            stats.PendingCount.Should().Be(0);
            stats.SentToday.Should().Be(209);

            var files = await outbox.GetFilesAsync();
            files.Should().ContainSingle();
            files[0].Status.Should().Be(FileStatus.Parsed);
            files[0].ReceiptsCount.Should().Be(209);
            files[0].NewReceipts.Should().Be(209);

            handler.ReceiptBodies.Should().HaveCount(3, "209 чеков при батче 100 — это три запроса");

            var totalReceipts = 0;
            foreach (var body in handler.ReceiptBodies)
            {
                using var document = JsonDocument.Parse(body);
                var rootElement = document.RootElement;
                rootElement.GetProperty("source").GetProperty("doka_org_id").GetString()
                    .Should().Be("915612757914");
                rootElement.GetProperty("file").GetProperty("name").GetString()
                    .Should().StartWith("Обмен_Продаж_");
                totalReceipts += rootElement.GetProperty("receipts").GetArrayLength();
            }

            totalReceipts.Should().Be(209);

            var snapshot = await service.GetSnapshotAsync();
            snapshot.Status.Should().Be(AgentStatus.Idle);
            snapshot.LastSuccessAt.Should().NotBeNull();
            snapshot.SourceName.Should().Be("ИП Струк Е. Н.");

            // Повторный запуск не должен отправлять ничего заново.
            var before = handler.ReceiptBodies.Count;
            await service.RunNowAsync();
            handler.ReceiptBodies.Should().HaveCount(before);

            var state = await outbox.GetStateAsync();
            state.ReceiptsCount.Should().Be(209);
        }
        finally
        {
            try
            {
                Directory.Delete(root, recursive: true);
            }
            catch
            {
                // Не критично для результата теста.
            }
        }
    }

    [Fact]
    public async Task Failed_heartbeat_marks_status_as_error()
    {
        var root = Path.Combine(Path.GetTempPath(), "posagent-tests", "hb-" + Guid.NewGuid().ToString("N"));
        var baseDir = Path.Combine(root, "BASE");
        Directory.CreateDirectory(baseDir);

        try
        {
            var source = Path.Combine(AppContext.BaseDirectory, "samples", "shop_2026-10-27.xml");
            var target = Path.Combine(baseDir, "Обмен_Продаж_360900586761_27.10.2026_17.59.06.xml");
            File.Copy(source, target);
            File.SetLastWriteTimeUtc(target, DateTime.UtcNow.AddMinutes(-10));

            var paths = new AppPaths(root);
            paths.EnsureDirectories();
            var settingsStore = new SettingsStore(paths);
            var settings = settingsStore.Load(out _);
            settings.Connection.BaseUrl = "http://localhost";
            settings.SetApiKey("test-key");
            settings.Source.Folder = baseDir;
            settings.Schedule.RunOnStartup = false;
            settingsStore.Save(settings);

            using var outbox = new OutboxStore(paths.DatabaseFile);
            outbox.Initialize();

            // Приём чеков работает, heartbeat — 500.
            using var api = new PosApiClient(new HttpClient(new HeartbeatFailingHandler()));
            await using var service = new SyncService(
                paths,
                settingsStore,
                outbox,
                api,
                new LoggerConfiguration().CreateLogger());

            await service.RunNowAsync();

            var stats = await outbox.GetStatsAsync();
            stats.PendingCount.Should().Be(0, "чеки должны уйти, несмотря на сбой heartbeat");

            var snapshot = await service.GetSnapshotAsync();
            snapshot.Status.Should().Be(AgentStatus.Error);
            snapshot.LastError.Should().Contain("Нет связи");
        }
        finally
        {
            try
            {
                Directory.Delete(root, recursive: true);
            }
            catch
            {
                // Не критично.
            }
        }
    }

    private sealed class HeartbeatFailingHandler : HttpMessageHandler
    {
        protected override async Task<HttpResponseMessage> SendAsync(
            HttpRequestMessage request,
            CancellationToken cancellationToken)
        {
            var path = request.RequestUri!.AbsolutePath;
            if (path.EndsWith("/heartbeat", StringComparison.Ordinal))
            {
                return new HttpResponseMessage(HttpStatusCode.InternalServerError);
            }

            var body = request.Content is null ? string.Empty : await request.Content.ReadAsStringAsync(cancellationToken);
            using var document = JsonDocument.Parse(body);
            var builder = new StringBuilder("""{"server_time":""").Append(JsonSerializer.Serialize(DateTimeOffset.Now)).Append(",\"results\":[");
            var first = true;
            foreach (var receipt in document.RootElement.GetProperty("receipts").EnumerateArray())
            {
                if (!first)
                {
                    builder.Append(',');
                }

                first = false;
                builder.Append("""{"guid":""")
                    .Append(JsonSerializer.Serialize(receipt.GetProperty("guid").GetString()))
                    .Append(""","status":"posted"}""");
            }

            builder.Append("]}");
            return new HttpResponseMessage(HttpStatusCode.OK)
            {
                Content = new StringContent(builder.ToString(), Encoding.UTF8, "application/json"),
            };
        }
    }

    [Fact]
    public async Task Import_from_cutoff_skips_old_files_on_first_run()
    {
        var root = Path.Combine(Path.GetTempPath(), "posagent-tests", "cutoff-" + Guid.NewGuid().ToString("N"));
        var baseDir = Path.Combine(root, "BASE");
        Directory.CreateDirectory(baseDir);

        try
        {
            var oldFile = Path.Combine(baseDir, "Обмен_Продаж_360900586761_24.10.2026_17.57.47.xml");
            var newFile = Path.Combine(baseDir, "Обмен_Продаж_360900586761_27.10.2026_17.59.06.xml");
            File.Copy(Path.Combine(AppContext.BaseDirectory, "samples", "shop_2026-10-24.xml"), oldFile);
            File.Copy(Path.Combine(AppContext.BaseDirectory, "samples", "shop_2026-10-27.xml"), newFile);
            File.SetLastWriteTimeUtc(oldFile, DateTime.UtcNow.AddHours(-2));
            File.SetLastWriteTimeUtc(newFile, DateTime.UtcNow.AddMinutes(-10));

            var paths = new AppPaths(root);
            paths.EnsureDirectories();
            var settingsStore = new SettingsStore(paths);
            var settings = settingsStore.Load(out _);
            settings.Connection.BaseUrl = "http://localhost";
            settings.SetApiKey("test-key");
            settings.Source.Folder = baseDir;
            settings.Source.ImportFrom = DateTime.Now.AddHours(-1).ToString("yyyy-MM-ddTHH:mm:ss");
            settings.Schedule.RunOnStartup = false;
            settingsStore.Save(settings);

            using var outbox = new OutboxStore(paths.DatabaseFile);
            outbox.Initialize();

            var handler = new RecordingHandler();
            using var api = new PosApiClient(new HttpClient(handler));
            await using var service = new SyncService(
                paths,
                settingsStore,
                outbox,
                api,
                new LoggerConfiguration().CreateLogger());

            await service.RunNowAsync();

            var files = await outbox.GetFilesAsync();
            files.Should().ContainSingle();
            files[0].Name.Should().Contain("27.10.2026", "файл старше точки отсчёта должен быть пропущен");

            var stats = await outbox.GetStatsAsync();
            stats.PendingCount.Should().Be(0);
            stats.SentToday.Should().Be(137, "в новом файле 137 чеков, старый не разбирался");
        }
        finally
        {
            try
            {
                Directory.Delete(root, recursive: true);
            }
            catch
            {
                // Не критично.
            }
        }
    }

    [Fact]
    public async Task Dry_run_counts_without_sending()
    {
        var root = Path.Combine(Path.GetTempPath(), "posagent-tests", "dry-" + Guid.NewGuid().ToString("N"));
        var baseDir = Path.Combine(root, "BASE");
        Directory.CreateDirectory(baseDir);

        try
        {
            var source = Path.Combine(AppContext.BaseDirectory, "samples", "shop_2026-10-27.xml");
            var target = Path.Combine(baseDir, "Обмен_Продаж_360900586761_27.10.2026_17.59.06.xml");
            File.Copy(source, target);
            File.SetLastWriteTimeUtc(target, DateTime.UtcNow.AddMinutes(-10));

            var paths = new AppPaths(root);
            paths.EnsureDirectories();
            var settingsStore = new SettingsStore(paths);
            var settings = settingsStore.Load(out _);
            settings.Connection.BaseUrl = "http://localhost";
            settings.SetApiKey("test-key");
            settings.Source.Folder = baseDir;
            settingsStore.Save(settings);

            using var outbox = new OutboxStore(paths.DatabaseFile);
            outbox.Initialize();

            var handler = new RecordingHandler();
            using var api = new PosApiClient(new HttpClient(handler));
            await using var service = new SyncService(
                paths,
                settingsStore,
                outbox,
                api,
                new LoggerConfiguration().CreateLogger());

            var result = await service.DryRunAsync(settings);

            result.Success.Should().BeTrue();
            result.Receipts.Should().Be(137);
            result.Lines.Should().Be(290);
            result.NewReceipts.Should().Be(137);
            result.Duplicates.Should().Be(0);
            handler.ReceiptBodies.Should().BeEmpty();
            (await outbox.GetStatsAsync()).PendingCount.Should().Be(0);
        }
        finally
        {
            try
            {
                Directory.Delete(root, recursive: true);
            }
            catch
            {
                // Не критично.
            }
        }
    }
}
