using System.Windows.Media;
using System.Windows.Threading;
using CommunityToolkit.Mvvm.ComponentModel;
using CommunityToolkit.Mvvm.Input;
using PosAgent.App.Services;
using PosAgent.Core;
using PosAgent.Core.Infrastructure;
using PosAgent.Core.Logging;
using PosAgent.Core.Outbox;
using PosAgent.Core.Scheduling;
using PosAgent.Core.Settings;

namespace PosAgent.App.ViewModels;

public sealed partial class MainViewModel : ObservableObject, IDisposable
{
    private static readonly Brush Green = Create("#1F9D55");
    private static readonly Brush Yellow = Create("#C98A00");
    private static readonly Brush Red = Create("#D64545");
    private static readonly Brush Gray = Create("#9AA3AF");
    private static readonly Brush Blue = Create("#2F6FED");

    private readonly SyncService _sync;
    private readonly AppPaths _paths;
    private readonly DialogService _dialogs;
    private readonly DispatcherTimer _timer;
    private bool _refreshing;

    public MainViewModel(
        SyncService sync,
        SettingsStore store,
        AppPaths paths,
        OutboxStore outbox,
        DialogService dialogs,
        InMemoryLogSink sink,
        Dispatcher dispatcher)
    {
        _sync = sync;
        _paths = paths;
        _dialogs = dialogs;

        Log = new LogViewModel(sink, dialogs, paths, dispatcher);
        Settings = new SettingsViewModel(store, sync, dialogs);
        Diagnostics = new DiagnosticsViewModel(outbox, sync, store, paths, dialogs);

        Settings.SettingsSaved += OnSettingsSaved;
        _sync.StateChanged += OnSyncStateChanged;

        _timer = new DispatcherTimer(DispatcherPriority.Background)
        {
            Interval = TimeSpan.FromSeconds(2),
        };
        _timer.Tick += OnTimerTick;
        _timer.Start();

        _ = RefreshAsync();
        _ = Diagnostics.ReloadAsync();
    }

    public LogViewModel Log { get; }

    public SettingsViewModel Settings { get; }

    public DiagnosticsViewModel Diagnostics { get; }

    public event Action<SyncSnapshot>? SnapshotUpdated;

    [ObservableProperty]
    private string _statusText = "Не настроен";

    [ObservableProperty]
    private Brush _statusBrush = Gray;

    [ObservableProperty]
    private string _updatedText = string.Empty;

    [ObservableProperty]
    private string _lastSuccessText = "—";

    [ObservableProperty]
    private string _nextRunText = "—";

    [ObservableProperty]
    private string _filesTodayText = "0";

    [ObservableProperty]
    private string _sentTodayText = "0";

    [ObservableProperty]
    private string _pendingText = "0";

    [ObservableProperty]
    private string _rejectedText = "0";

    [ObservableProperty]
    private string _sourceName = "—";

    [ObservableProperty]
    private string _orgAndFn = "—";

    [ObservableProperty]
    private string _installId = "—";

    [ObservableProperty]
    private string _hostText = $"{AppInfo.HostName} · версия {AppInfo.Version}";

    [ObservableProperty]
    private bool _hasError;

    [ObservableProperty]
    private string _lastError = string.Empty;

    [ObservableProperty]
    private string _lastErrorDetail = string.Empty;

    [ObservableProperty]
    private bool _hasClockDrift;

    [ObservableProperty]
    private string _clockDriftText = string.Empty;

    [ObservableProperty]
    private bool _isPaused;

    [ObservableProperty]
    private string _pauseButtonText = "Пауза";

    [ObservableProperty]
    private bool _isRunning;

    [ObservableProperty]
    private int _selectedTabIndex;

    public string FooterText => $"Версия {AppInfo.Version} · {AppInfo.HostName} · {_paths.DataDirectory}";

    public bool CanSync => !IsRunning;

    partial void OnIsRunningChanged(bool value) => OnPropertyChanged(nameof(CanSync));

    partial void OnSelectedTabIndexChanged(int value)
    {
        if (value == 3)
        {
            _ = Diagnostics.ReloadAsync();
        }
    }

    public async Task RefreshAsync()
    {
        if (_refreshing)
        {
            return;
        }

        _refreshing = true;
        try
        {
            var snapshot = await Task.Run(() => _sync.GetSnapshotAsync());

            StatusText = snapshot.StatusText;
            StatusBrush = BrushFor(snapshot.Status);
            UpdatedText = $"Обновлено {snapshot.UpdatedAt:HH:mm:ss}";

            LastSuccessText = snapshot.LastSuccessAt is null
                ? "ещё не было"
                : snapshot.LastSuccessAt.Value.ToLocalTime().ToString("dd.MM.yyyy HH:mm:ss");

            NextRunText = !snapshot.Configured || snapshot.Paused
                ? "—"
                : snapshot.NextRunAt?.ToLocalTime().ToString("dd.MM.yyyy HH:mm") ?? "—";

            FilesTodayText = snapshot.FilesToday.ToString();
            SentTodayText = snapshot.SentToday.ToString();
            PendingText = snapshot.PendingCount.ToString();
            RejectedText = snapshot.RejectedCount.ToString();
            SourceName = snapshot.SourceName;
            OrgAndFn = $"{snapshot.DokaOrgId} / {snapshot.FnNumber}";
            InstallId = string.IsNullOrWhiteSpace(snapshot.InstallId) ? "—" : snapshot.InstallId;
            IsPaused = snapshot.Paused;
            PauseButtonText = snapshot.Paused ? "Продолжить" : "Пауза";
            IsRunning = snapshot.Status == AgentStatus.Running;

            HasError = !string.IsNullOrWhiteSpace(snapshot.LastError);
            LastError = snapshot.LastError ?? string.Empty;
            LastErrorDetail = snapshot.LastErrorDetail ?? snapshot.LastError ?? string.Empty;

            HasClockDrift = !string.IsNullOrWhiteSpace(snapshot.ClockDriftWarning);
            ClockDriftText = snapshot.ClockDriftWarning ?? string.Empty;

            SnapshotUpdated?.Invoke(snapshot);
        }
        catch (Exception ex)
        {
            Serilog.Log.Warning(ex, "Не удалось обновить состояние");
        }
        finally
        {
            _refreshing = false;
        }
    }

    [RelayCommand]
    private async Task SyncNowAsync()
    {
        if (IsRunning)
        {
            return;
        }

        IsRunning = true;
        try
        {
            await _sync.RunNowAsync();
            await RefreshAsync();
            await Diagnostics.ReloadAsync();
        }
        catch (Exception ex)
        {
            _dialogs.ShowError($"Синхронизация завершилась ошибкой: {ex.Message}");
        }
        finally
        {
            IsRunning = false;
        }
    }

    [RelayCommand]
    private async Task TogglePauseAsync()
    {
        if (IsPaused)
        {
            _sync.Resume();
        }
        else
        {
            _sync.Pause();
        }

        await RefreshAsync();
    }

    [RelayCommand]
    private void OpenLogTab() => SelectedTabIndex = 1;

    [RelayCommand]
    private void ShowErrorDetails()
    {
        var text = string.IsNullOrWhiteSpace(LastErrorDetail) ? LastError : LastErrorDetail;
        _dialogs.ShowError(string.IsNullOrWhiteSpace(text) ? "Ошибок нет." : text);
    }

    [RelayCommand]
    private void OpenLogFolder() => _dialogs.OpenFolder(_paths.LogDirectory);

    [RelayCommand]
    private void OpenDataFolder() => _dialogs.OpenFolder(_paths.DataDirectory);

    [RelayCommand]
    private async Task OpenDiagnosticsAsync()
    {
        SelectedTabIndex = 3;
        await Diagnostics.ReloadAsync();
    }

    private void OnTimerTick(object? sender, EventArgs e)
    {
        _ = RefreshAsync();
    }

    private void OnSyncStateChanged(object? sender, EventArgs e)
    {
        System.Windows.Application.Current?.Dispatcher.BeginInvoke(new Action(() => _ = RefreshAsync()));
    }

    private void OnSettingsSaved()
    {
        _ = RefreshAsync();
        _ = Diagnostics.ReloadAsync();
    }

    private static Brush BrushFor(AgentStatus status) => status switch
    {
        AgentStatus.Idle => Green,
        AgentStatus.Running => Blue,
        AgentStatus.Waiting or AgentStatus.Paused => Yellow,
        AgentStatus.Error or AgentStatus.AuthError => Red,
        _ => Gray,
    };

    private static Brush Create(string color)
    {
        var brush = new SolidColorBrush((Color)ColorConverter.ConvertFromString(color));
        brush.Freeze();
        return brush;
    }

    public void Dispose()
    {
        _timer.Stop();
        _timer.Tick -= OnTimerTick;
        _sync.StateChanged -= OnSyncStateChanged;
        Settings.SettingsSaved -= OnSettingsSaved;
        Log.Dispose();
    }
}
