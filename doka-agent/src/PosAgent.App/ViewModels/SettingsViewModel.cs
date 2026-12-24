using CommunityToolkit.Mvvm.ComponentModel;
using CommunityToolkit.Mvvm.Input;
using PosAgent.App.Services;
using PosAgent.Core.Infrastructure;
using PosAgent.Core.Scheduling;
using PosAgent.Core.Settings;

namespace PosAgent.App.ViewModels;

public sealed partial class SettingsViewModel : ObservableObject
{
    private readonly SettingsStore _store;
    private readonly SyncService _sync;
    private readonly DialogService _dialogs;

    private AppSettings _base = new();
    private string _importFrom = string.Empty;

    public SettingsViewModel(SettingsStore store, SyncService sync, DialogService dialogs)
    {
        _store = store;
        _sync = sync;
        _dialogs = dialogs;
        Load();
    }

    public IReadOnlyList<string> LogLevels { get; } = SettingsValidator.LogLevels;

    public event Action? SettingsSaved;

    [ObservableProperty]
    private string _baseUrl = string.Empty;

    [ObservableProperty]
    private string _apiKey = string.Empty;

    [ObservableProperty]
    private string _timeoutSeconds = "30";

    [ObservableProperty]
    private string _folder = string.Empty;

    [ObservableProperty]
    private string _filePattern = string.Empty;

    [ObservableProperty]
    private string _expectedDokaOrgId = string.Empty;

    [ObservableProperty]
    private bool _skipExisting;

    /// <summary>Человекочитаемое описание точки отсчёта.</summary>
    [ObservableProperty]
    private string _importFromDisplay = string.Empty;

    [ObservableProperty]
    private string _dailyAt = string.Empty;

    [ObservableProperty]
    private string _retryUntil = string.Empty;

    [ObservableProperty]
    private string _retryIntervalMinutes = "10";

    [ObservableProperty]
    private bool _runOnStartup;

    [ObservableProperty]
    private string _batchSize = "100";

    [ObservableProperty]
    private bool _autoStart;

    [ObservableProperty]
    private bool _startMinimized;

    [ObservableProperty]
    private string _logLevel = "Information";

    [ObservableProperty]
    private string _logRetentionDays = "30";

    [ObservableProperty]
    private string _statusMessage = string.Empty;

    [ObservableProperty]
    private bool _statusIsError;

    [ObservableProperty]
    private bool _isBusy;

    [ObservableProperty]
    private string _validationText = string.Empty;

    [ObservableProperty]
    private string _autoStartHint = string.Empty;

    public void Load()
    {
        _base = _store.Load(out var warning);
        var settings = _base;

        BaseUrl = settings.Connection.BaseUrl;
        ApiKey = settings.GetApiKey();
        TimeoutSeconds = settings.Connection.TimeoutSeconds.ToString();
        Folder = settings.Source.Folder;
        FilePattern = settings.Source.FilePattern;
        ExpectedDokaOrgId = settings.Source.ExpectedDokaOrgId;
        _importFrom = settings.Source.ImportFrom ?? string.Empty;
        SkipExisting = _importFrom.Length > 0;
        ImportFromDisplay = DescribeImportFrom(_importFrom);
        DailyAt = settings.Schedule.DailyAt;
        RetryUntil = settings.Schedule.RetryUntil;
        RetryIntervalMinutes = settings.Schedule.RetryIntervalMinutes.ToString();
        RunOnStartup = settings.Schedule.RunOnStartup;
        BatchSize = settings.Upload.BatchSize.ToString();
        AutoStart = AutoStartService.IsEnabled;
        StartMinimized = settings.App.StartMinimized;
        LogLevel = settings.App.LogLevel;
        LogRetentionDays = settings.App.LogRetentionDays.ToString();

        AutoStartHint = AutoStartService.IsMachineWide
            ? "Автозапуск настроен установщиком для всех пользователей."
            : "Автозапуск через HKCU\\...\\Run, права администратора не требуются.";

        if (!string.IsNullOrWhiteSpace(warning))
        {
            StatusIsError = true;
            StatusMessage = warning;
        }
        else
        {
            StatusIsError = false;
            StatusMessage = string.Empty;
        }

        ValidationText = string.Empty;
    }

    [RelayCommand]
    private void Browse()
    {
        var selected = _dialogs.PickFolder(Folder);
        if (selected is not null)
        {
            Folder = selected;
        }
    }

    partial void OnSkipExistingChanged(bool value)
    {
        if (value)
        {
            if (string.IsNullOrWhiteSpace(_importFrom))
            {
                _importFrom = DateTime.Now.ToString("yyyy-MM-ddTHH:mm:ss");
            }
        }
        else
        {
            _importFrom = string.Empty;
        }

        ImportFromDisplay = DescribeImportFrom(_importFrom);
    }

    [RelayCommand]
    private void SetCutoffNow()
    {
        _importFrom = DateTime.Now.ToString("yyyy-MM-ddTHH:mm:ss");
        SkipExisting = true;
        ImportFromDisplay = DescribeImportFrom(_importFrom);
    }

    private static string DescribeImportFrom(string value)
    {
        if (string.IsNullOrWhiteSpace(value))
        {
            return "Импортируются все найденные файлы, включая старые выгрузки.";
        }

        return SettingsValidator.TryParseImportFrom(value, out var moment)
            ? $"Файлы, изменённые до {moment.LocalDateTime:dd.MM.yyyy HH:mm}, пропускаются."
            : "Начало импорта указано неверно.";
    }

    [RelayCommand]
    private void CheckFolder()
    {
        if (!Directory.Exists(Folder))
        {
            _dialogs.ShowError($"Папка не найдена:\n{Folder}");
            return;
        }

        try
        {
            var folder = new DirectoryInfo(Folder);
            var files = folder.EnumerateFiles(
                    string.IsNullOrWhiteSpace(FilePattern) ? "*.*" : FilePattern,
                    SearchOption.AllDirectories)
                .OrderByDescending(file => file.LastWriteTimeUtc)
                .Take(5)
                .ToList();

            var all = folder.EnumerateFiles(
                    string.IsNullOrWhiteSpace(FilePattern) ? "*.*" : FilePattern,
                    SearchOption.AllDirectories)
                .Count();

            var text = files.Count == 0
                ? $"Папка доступна. Файлов по маске «{FilePattern}» не найдено."
                : $"Папка доступна. Найдено файлов: {all}.\nПоследние:\n" +
                  string.Join('\n', files.Select(file => $"  {file.Name}  {file.LastWriteTime:dd.MM.yyyy HH:mm}"));

            _dialogs.ShowInfo(text);
        }
        catch (Exception ex)
        {
            _dialogs.ShowError($"Не удалось прочитать папку: {ex.Message}");
        }
    }

    [RelayCommand]
    private async Task TestConnectionAsync()
    {
        if (IsBusy)
        {
            return;
        }

        var settings = BuildSettings(out var errors);
        if (errors.Count > 0)
        {
            ValidationText = string.Join(Environment.NewLine, errors.Distinct());
            StatusIsError = true;
            StatusMessage = "Проверка невозможна: исправьте настройки.";
            return;
        }

        IsBusy = true;
        try
        {
            var result = await _sync.TestConnectionAsync(settings);
            StatusIsError = !result.Success;
            StatusMessage = result.Message;
            ValidationText = string.Empty;
        }
        finally
        {
            IsBusy = false;
        }
    }

    [RelayCommand]
    private async Task SaveAsync()
    {
        var settings = BuildSettings(out var errors);
        if (errors.Count > 0)
        {
            ValidationText = string.Join(Environment.NewLine, errors.Distinct());
            StatusIsError = true;
            StatusMessage = "Настройки не сохранены.";
            return;
        }

        try
        {
            _store.Save(settings);
            _base = settings;
            _sync.ApplySettings(settings);

            var suffix = string.Empty;
            if (settings.App.AutoStart)
            {
                if (!AutoStartService.IsMachineWide &&
                    !AutoStartService.Enable(settings.App.StartMinimized, out var error))
                {
                    suffix = $" Автозапуск не включён: {error}";
                }
            }
            else if (AutoStartService.IsEnabled && !AutoStartService.Disable(out var error))
            {
                suffix = $" {error}";
            }

            ValidationText = string.Empty;
            StatusIsError = suffix.Length > 0;
            StatusMessage = $"Сохранено в {DateTime.Now:HH:mm:ss}.{suffix}";
            AutoStartHint = AutoStartService.IsMachineWide
                ? "Автозапуск настроен установщиком для всех пользователей."
                : "Автозапуск через HKCU\\...\\Run, права администратора не требуются.";

            SettingsSaved?.Invoke();
        }
        catch (Exception ex)
        {
            StatusIsError = true;
            StatusMessage = "Не удалось сохранить настройки: " + ex.Message;
        }

        await Task.CompletedTask;
    }

    [RelayCommand]
    private void Reload()
    {
        Load();
        StatusMessage = "Изменения отменены.";
        StatusIsError = false;
    }

    private AppSettings BuildSettings(out List<string> errors)
    {
        errors = [];
        var settings = _base.Clone();

        settings.Connection.BaseUrl = BaseUrl.Trim();
        settings.SetApiKey(ApiKey.Trim());

        if (int.TryParse(TimeoutSeconds, out var timeout))
        {
            settings.Connection.TimeoutSeconds = timeout;
        }
        else
        {
            errors.Add("Таймаут должен быть целым числом секунд.");
        }

        settings.Source.Folder = Folder.Trim();
        settings.Source.FilePattern = FilePattern.Trim();
        settings.Source.ExpectedDokaOrgId = ExpectedDokaOrgId.Trim();
        settings.Source.ImportFrom = _importFrom;

        settings.Schedule.DailyAt = DailyAt.Trim();
        settings.Schedule.RetryUntil = RetryUntil.Trim();
        if (int.TryParse(RetryIntervalMinutes, out var interval))
        {
            settings.Schedule.RetryIntervalMinutes = interval;
        }
        else
        {
            errors.Add("Интервал догона должен быть целым числом минут.");
        }

        settings.Schedule.RunOnStartup = RunOnStartup;

        if (int.TryParse(BatchSize, out var batch))
        {
            settings.Upload.BatchSize = batch;
        }
        else
        {
            errors.Add("Размер батча должен быть целым числом.");
        }

        settings.App.AutoStart = AutoStart;
        settings.App.StartMinimized = StartMinimized;
        settings.App.LogLevel = LogLevel;
        if (int.TryParse(LogRetentionDays, out var retention))
        {
            settings.App.LogRetentionDays = retention;
        }
        else
        {
            errors.Add("Срок хранения логов должен быть целым числом дней.");
        }

        errors.AddRange(SettingsValidator.Validate(settings));
        return settings;
    }
}
