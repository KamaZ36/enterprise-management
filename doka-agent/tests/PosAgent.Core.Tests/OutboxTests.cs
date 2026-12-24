using System.Text.Json;
using FluentAssertions;
using PosAgent.Core.Doka;
using PosAgent.Core.Outbox;
using PosAgent.Core.Upload;

namespace PosAgent.Core.Tests;

public sealed class OutboxTests : IDisposable
{
    private static readonly TimeZoneInfo TestZone =
        TimeZoneInfo.CreateCustomTimeZone("test+03", TimeSpan.FromHours(3), "test+03", "test+03");

    private readonly string _dbPath;

    public OutboxTests()
    {
        _dbPath = Path.Combine(Path.GetTempPath(), "posagent-tests", Guid.NewGuid().ToString("N") + ".db");
    }

    private static string Sample(string name) =>
        Path.Combine(AppContext.BaseDirectory, "samples", name);

    private static ParsedJournal Parse(string name) => new XmlJournalParser(TestZone).ParseFile(Sample(name));

    private static List<OutboxReceipt> ToRows(ParsedJournal journal) =>
        journal.Receipts.Select(receipt => new OutboxReceipt
        {
            Guid = receipt.Guid,
            OccurredAt = receipt.OccurredAt,
            Kind = receipt.Kind,
            TotalKopecks = receipt.TotalKopecks,
            PayloadJson = JsonSerializer.Serialize(ReceiptMapper.ToApiModel(receipt), PosJson.Options),
        }).ToList();

    [Fact]
    public async Task Same_file_is_not_added_twice()
    {
        using var store = new OutboxStore(_dbPath);
        store.Initialize();

        var file = new OutboxFile
        {
            Path = @"C:\DoKa\BASE\a.xml",
            Name = "a.xml",
            Sha256 = "abc",
            SizeBytes = 10,
        };

        var first = await store.AddFileAsync(file);
        var second = await store.AddFileAsync(file);

        first.IsNew.Should().BeTrue();
        second.IsNew.Should().BeFalse();
        second.Id.Should().Be(first.Id);
    }

    [Fact]
    public async Task Overlapping_windows_do_not_duplicate_receipts()
    {
        using var store = new OutboxStore(_dbPath);
        store.Initialize();

        var first = Parse("cafe_2026-10-24.xml");
        var second = Parse("cafe_2026-10-27.xml");

        var overlap = second.Receipts.Count(r => first.Receipts.Any(x => x.Guid == r.Guid));
        overlap.Should().BeGreaterThan(0, "четырёхдневное окно перекрывается");

        var (fileId1, _) = await store.AddFileAsync(new OutboxFile
        {
            Path = @"C:\DoKa\BASE\1.xml",
            Name = "1.xml",
            Sha256 = "sha1",
            SizeBytes = 1,
        });

        var inserted1 = await store.AddReceiptsAsync(fileId1, ToRows(first));
        inserted1.Should().Be(first.Receipts.Count);

        var (fileId2, _) = await store.AddFileAsync(new OutboxFile
        {
            Path = @"C:\DoKa\BASE\2.xml",
            Name = "2.xml",
            Sha256 = "sha2",
            SizeBytes = 1,
        });

        var inserted2 = await store.AddReceiptsAsync(fileId2, ToRows(second));

        inserted2.Should().Be(second.Receipts.Count - overlap);

        var guids = await store.GetAllGuidsAsync();
        var expected = first.Receipts.Concat(second.Receipts).Select(r => r.Guid).Distinct().Count();
        guids.Should().HaveCount(expected);

        var stats = await store.GetStatsAsync();
        stats.PendingCount.Should().Be(expected);
    }

    [Fact]
    public async Task Failed_attempt_is_postponed_and_then_retried()
    {
        using var store = new OutboxStore(_dbPath);
        store.Initialize();

        var journal = Parse("shop_2026-10-27.xml");
        var (fileId, _) = await store.AddFileAsync(new OutboxFile
        {
            Path = @"C:\DoKa\BASE\shop.xml",
            Name = "shop.xml",
            Sha256 = "shop",
            SizeBytes = 1,
        });
        await store.AddReceiptsAsync(fileId, ToRows(journal));

        var pendingNow = await store.GetPendingAsync(1000, DateTimeOffset.UtcNow);
        pendingNow.Should().HaveCount(journal.Receipts.Count);
        pendingNow.Select(p => p.FileName).Should().OnlyContain(name => name == "shop.xml");

        var guids = pendingNow.Select(p => p.Guid).ToList();
        await store.MarkAttemptFailedAsync(guids, "нет сети", DateTimeOffset.UtcNow.AddMinutes(5));

        var pendingAgain = await store.GetPendingAsync(1000, DateTimeOffset.UtcNow);
        pendingAgain.Should().BeEmpty();

        var pendingLater = await store.GetPendingAsync(1000, DateTimeOffset.UtcNow.AddMinutes(6));
        pendingLater.Should().HaveCount(journal.Receipts.Count);
        pendingLater.Should().OnlyContain(p => p.Attempts == 1);

        await store.MarkSentAsync(guids.Take(4), "posted");
        var stats = await store.GetStatsAsync();
        stats.PendingCount.Should().Be(journal.Receipts.Count - 4);
        stats.SentToday.Should().Be(4);
    }

    [Fact]
    public async Task Rejected_receipts_can_be_retried_explicitly()
    {
        using var store = new OutboxStore(_dbPath);
        store.Initialize();

        var journal = Parse("shop_2026-10-27.xml");
        var (fileId, _) = await store.AddFileAsync(new OutboxFile
        {
            Path = @"C:\DoKa\BASE\r.xml",
            Name = "r.xml",
            Sha256 = "r",
            SizeBytes = 1,
        });
        await store.AddReceiptsAsync(fileId, ToRows(journal));

        var all = (await store.GetAllGuidsAsync()).ToList();
        await store.MarkRejectedAsync(all.Take(3), "битые данные");

        (await store.GetStatsAsync()).RejectedCount.Should().Be(3);

        var reset = await store.ResetFailedAsync();
        reset.Should().Be(3);
        (await store.GetStatsAsync()).PendingCount.Should().Be(journal.Receipts.Count);
        (await store.GetStatsAsync()).RejectedCount.Should().Be(0);
    }

    [Fact]
    public async Task File_completion_stores_diagnostics()
    {
        using var store = new OutboxStore(_dbPath);
        store.Initialize();

        var journal = Parse("shop_2026-10-27.xml");
        var (fileId, _) = await store.AddFileAsync(new OutboxFile
        {
            Path = @"C:\DoKa\BASE\d.xml",
            Name = "d.xml",
            Sha256 = "d",
            SizeBytes = 100,
            ExportedAt = journal.Header.ExportedAt,
            DokaOrgId = journal.Header.DokaOrgId,
            OrganizationName = journal.Header.OrganizationName,
            FnNumber = journal.Receipts[0].FnNumber,
        });
        var inserted = await store.AddReceiptsAsync(fileId, ToRows(journal));
        await store.CompleteFileAsync(
            fileId,
            FileStatus.Parsed,
            journal.Receipts.Count,
            journal.LineCount,
            journal.TotalKopecks,
            inserted);

        var files = await store.GetFilesAsync();
        files.Should().ContainSingle();
        files[0].ReceiptsCount.Should().Be(journal.Receipts.Count);
        files[0].TotalKopecks.Should().Be(journal.TotalKopecks);
        files[0].NewReceipts.Should().Be(inserted);

        var state = await store.GetStateAsync();
        state.FilesCount.Should().Be(1);
        state.ReceiptsCount.Should().Be(journal.Receipts.Count);
        state.LatestOrgName.Should().Be(journal.Header.OrganizationName);
    }

    public void Dispose()
    {
        foreach (var path in new[] { _dbPath, _dbPath + "-wal", _dbPath + "-shm" })
        {
            try
            {
                if (File.Exists(path))
                {
                    File.Delete(path);
                }
            }
            catch
            {
                // Тестовые файлы могут остаться — не влияет на результат.
            }
        }
    }
}
