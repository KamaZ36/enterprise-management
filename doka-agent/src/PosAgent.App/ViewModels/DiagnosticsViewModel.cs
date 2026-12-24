using System.Collections.ObjectModel;
using System.IO.Compression;
using System.Runtime.InteropServices;
using System.Text;
using System.Text.Json;
using CommunityToolkit.Mvvm.ComponentModel;
using CommunityToolkit.Mvvm.Input;
using PosAgent.App.Services;
using PosAgent.Core;
using PosAgent.Core.Infrastructure;
using PosAgent.Core.Outbox;
using PosAgent.Core.Scheduling;
using PosAgent.Core.Settings;

namespace PosAgent.App.ViewModels;

public sealed class FileRow
{
    public FileRow(FileListItem item)
    {
        Item = item;
    }

    public FileListItem Item { get; }

    public string Name => Item.Name;

    public string ExportedText => Item.ExportedAt?.ToLocalTime().ToString("dd.MM.yyyy HH:mm") ?? "—";

    public string SizeText => $"{Item.SizeBytes / 1024.0:0} КБ";

    public string Hash => Item.Sha256.Length > 8 ? Item.Sha256[..8] : Item.Sha256;

    public string StatusText => Item.Status switch
    {
        FileStatus.Parsed => "разобран",
        FileStatus.Skipped => "пропущен",
        FileStatus.Error => "ошибка",
        FileStatus.New => "новый",
        _ => Item.Status,
    };

    public int ReceiptsCount => Item.ReceiptsCount;

    public int LinesCount => Item.LinesCount;

    public string TotalText => $"{Item.TotalKopecks / 100m:0.00}";

    public int NewReceipts => Item.NewReceipts;

    public string Error => Item.Error ?? string.Empty;
}

public sealed partial class DiagnosticsViewModel : ObservableObject
{
    private readonly OutboxStore _outbox;
    private readonly SyncService _sync;
    private readonly SettingsStore _store;
    private readonly AppPaths _paths;
    private readonly DialogService _dialogs;

    public DiagnosticsViewModel(
        OutboxStore outbox,
        SyncService sync,
        SettingsStore store,
        AppPaths paths,
        DialogService dialogs)
    {
        _outbox = outbox;
        _sync = sync;
        _store = store;
        _paths = paths;
        _dialogs = dialogs;
    }

    public ObservableCollection<FileRow> Files { get; } = [];

    [ObservableProperty]
    private string _dbPath = string.Empty;

    [ObservableProperty]
    private string _dbSize = string.Empty;

    [ObservableProperty]
    private string _dbVersion = string.Empty;

    [ObservableProperty]
    private string _dbCounts = string.Empty;

    [ObservableProperty]
    private bool _isBusy;

    [ObservableProperty]
    private string _lastDryRun = string.Empty;

    [RelayCommand]
    private async Task RefreshAsync()
    {
        await ReloadAsync();
    }

    /// <summary>Публичная точка обновления для родительской ViewModel.</summary>
    public async Task ReloadAsync()
    {
        if (IsBusy)
        {
            return;
        }

        IsBusy = true;
        try
        {
            var files = await _outbox.GetFilesAsync();
            var state = await _outbox.GetStateAsync();

            Files.Clear();
            foreach (var file in files)
            {
                Files.Add(new FileRow(file));
            }

            DbPath = state.Path;
            DbSize = $"{state.SizeBytes / 1024.0 / 1024.0:0.00} МБ";
            DbVersion = state.UserVersion.ToString();
            DbCounts = $"файлов {state.FilesCount}, чеков {state.ReceiptsCount}, в очереди {state.PendingCount}";
        }
        catch (Exception ex)
        {
            _dialogs.ShowError($"Не удалось прочитать состояние базы: {ex.Message}");
        }
        finally
        {
            IsBusy = false;
        }
    }

    [RelayCommand]
    private async Task DryRunAsync()
    {
        if (IsBusy)
        {
            return;
        }

        IsBusy = true;
        try
        {
            var settings = _sync.Settings;
            var result = await _sync.DryRunAsync(settings);

            if (!result.Success)
            {
                LastDryRun = $"Сухой прогон не выполнен: {result.Message}";
                _dialogs.ShowError(LastDryRun);
                return;
            }

            var text = new StringBuilder()
                .AppendLine($"Файл: {result.FileName}")
                .AppendLine($"Дата выгрузки: {result.ExportedAt?.ToLocalTime():dd.MM.yyyy HH:mm:ss}")
                .AppendLine()
                .AppendLine($"Чеков:            {result.Receipts}")
                .AppendLine($"Строк:            {result.Lines}")
                .AppendLine($"Сумма:            {result.TotalKopecks / 100m:0.00} ₽")
                .AppendLine($"Новых чеков:      {result.NewReceipts}")
                .AppendLine($"Дублей в базе:    {result.Duplicates}")
                .AppendLine($"Предупреждений:   {result.Warnings}")
                .AppendLine()
                .Append(result.Message)
                .ToString();

            LastDryRun = $"Сухой прогон {DateTime.Now:HH:mm:ss}: чеков {result.Receipts}, новых {result.NewReceipts}, дублей {result.Duplicates}. Ничего не отправлено.";
            _dialogs.ShowInfo(text);
        }
        finally
        {
            IsBusy = false;
        }
    }

    [RelayCommand]
    private async Task RetryFailedAsync()
    {
        if (IsBusy)
        {
            return;
        }

        IsBusy = true;
        try
        {
            var count = await _outbox.ResetFailedAsync();
            await RefreshAsync();
            _dialogs.ShowInfo(count == 0
                ? "Ошибок в очереди нет."
                : $"Сброшено записей: {count}. Они будут отправлены при следующей синхронизации.");
        }
        finally
        {
            IsBusy = false;
        }
    }

    [RelayCommand]
    private async Task ExportDiagnosticsAsync()
    {
        if (IsBusy)
        {
            return;
        }

        var zipPath = _dialogs.PickSaveFile(
            $"posagent-diagnostics-{DateTime.Now:yyyyMMdd-HHmmss}.zip",
            "ZIP-архив (*.zip)|*.zip");

        if (zipPath is null)
        {
            return;
        }

        IsBusy = true;
        try
        {
            var files = await _outbox.GetFilesAsync();
            var receipts = await _outbox.GetReceiptRowsAsync();
            var state = await _outbox.GetStateAsync();
            var settings = _store.Load(out _);

            using var archive = ZipFile.Open(zipPath, ZipArchiveMode.Create);

            AddText(archive, "info.txt", BuildInfo(state, settings));
            AddText(archive, "config.json", BuildSafeConfig(settings));
            AddText(archive, "files.csv", BuildFilesCsv(files));
            AddText(archive, "receipts.csv", BuildReceiptsCsv(receipts));

            if (Directory.Exists(_paths.LogDirectory))
            {
                var cutoff = DateTime.UtcNow.AddDays(-3);
                foreach (var log in Directory.GetFiles(_paths.LogDirectory, "agent-*.log"))
                {
                    if (File.GetLastWriteTimeUtc(log) >= cutoff)
                    {
                        archive.CreateEntryFromFile(log, "logs/" + Path.GetFileName(log), CompressionLevel.Optimal);
                    }
                }
            }

            _dialogs.ShowInfo($"Диагностика сохранена:\n{zipPath}");
        }
        catch (Exception ex)
        {
            _dialogs.ShowError($"Не удалось собрать диагностику: {ex.Message}");
        }
        finally
        {
            IsBusy = false;
        }
    }

    [RelayCommand]
    private void OpenDataFolder() => _dialogs.OpenFolder(_paths.DataDirectory);

    private static void AddText(ZipArchive archive, string name, string content)
    {
        var entry = archive.CreateEntry(name, CompressionLevel.Optimal);
        using var stream = entry.Open();
        using var writer = new StreamWriter(stream, new UTF8Encoding(encoderShouldEmitUTF8Identifier: true));
        writer.Write(content);
    }

    private static string BuildInfo(DbState state, AppSettings settings) =>
        new StringBuilder()
            .AppendLine("Myasnaya Derevnya — агент сбора продаж DoKa")
            .AppendLine($"Версия агента:   {AppInfo.Version}")
            .AppendLine($"ПК:              {AppInfo.HostName}")
            .AppendLine($"ОС:              {Environment.OSVersion}")
            .AppendLine($"Платформа:       {RuntimeInformation.FrameworkDescription}")
            .AppendLine($"Установка:       {settings.InstallId}")
            .AppendLine($"Каталог данных:  {Path.GetDirectoryName(state.Path)}")
            .AppendLine()
            .AppendLine($"База:            {state.Path}")
            .AppendLine($"Размер базы:     {state.SizeBytes} байт")
            .AppendLine($"Версия схемы:    {state.UserVersion}")
            .AppendLine($"Файлов:          {state.FilesCount}")
            .AppendLine($"Чеков:           {state.ReceiptsCount}")
            .AppendLine($"В очереди:       {state.PendingCount}")
            .AppendLine($"Источник:        {state.LatestOrgName ?? "-"} / {state.LatestDokaOrgId ?? "-"}")
            .AppendLine()
            .AppendLine("Настройки (без ключа):")
            .AppendLine($"  Сервер:        {settings.Connection.BaseUrl}")
            .AppendLine($"  Папка DoKa:    {settings.Source.Folder}")
            .AppendLine($"  Маска:         {settings.Source.FilePattern}")
            .AppendLine($"  ИДорг:         {settings.Source.ExpectedDokaOrgId}")
            .AppendLine($"  Начало импорта:{settings.Source.ImportFrom}")
            .AppendLine($"  Расписание:    {settings.Schedule.DailyAt} / догон до {settings.Schedule.RetryUntil}")
            .ToString();

    private static string BuildSafeConfig(AppSettings settings)
    {
        var safe = new
        {
            schemaVersion = settings.SchemaVersion,
            connection = new
            {
                baseUrl = settings.Connection.BaseUrl,
                apiKeyProtected = "<скрыто>",
                timeoutSeconds = settings.Connection.TimeoutSeconds,
            },
            source = settings.Source,
            schedule = settings.Schedule,
            upload = settings.Upload,
            app = settings.App,
            installId = settings.InstallId,
        };

        return JsonSerializer.Serialize(safe, new JsonSerializerOptions
        {
            WriteIndented = true,
            PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
        });
    }

    private static string BuildFilesCsv(IReadOnlyList<FileListItem> files)
    {
        var builder = new StringBuilder();
        builder.AppendLine("id;name;exported_at;first_seen;status;receipts;lines;total;new;error");
        foreach (var file in files)
        {
            builder.Append(file.Id).Append(';')
                .Append(Csv(file.Name)).Append(';')
                .Append(file.ExportedAt?.ToString("O") ?? string.Empty).Append(';')
                .Append(file.FirstSeenAt.ToString("O")).Append(';')
                .Append(file.Status).Append(';')
                .Append(file.ReceiptsCount).Append(';')
                .Append(file.LinesCount).Append(';')
                .Append(file.TotalKopecks).Append(';')
                .Append(file.NewReceipts).Append(';')
                .Append(Csv(file.Error ?? string.Empty))
                .AppendLine();
        }

        return builder.ToString();
    }

    private static string BuildReceiptsCsv(IReadOnlyList<ReceiptRow> receipts)
    {
        var builder = new StringBuilder();
        builder.AppendLine("guid;occurred_at;kind;total;status;server_status;attempts;last_error;sent_at");
        foreach (var receipt in receipts)
        {
            builder.Append(receipt.Guid).Append(';')
                .Append(receipt.OccurredAt.ToString("O")).Append(';')
                .Append(receipt.Kind).Append(';')
                .Append(receipt.TotalKopecks).Append(';')
                .Append(receipt.Status).Append(';')
                .Append(receipt.ServerStatus ?? string.Empty).Append(';')
                .Append(receipt.Attempts).Append(';')
                .Append(Csv(receipt.LastError ?? string.Empty)).Append(';')
                .Append(receipt.SentAt?.ToString("O") ?? string.Empty)
                .AppendLine();
        }

        return builder.ToString();
    }

    private static string Csv(string value) =>
        value.Replace(';', ',').Replace("\r", " ").Replace("\n", " ");
}
