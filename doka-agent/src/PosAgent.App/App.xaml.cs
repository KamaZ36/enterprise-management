using System.ComponentModel;
using System.Windows;
using System.Windows.Threading;
using PosAgent.App.Services;
using PosAgent.App.ViewModels;
using PosAgent.Core;
using PosAgent.Core.Infrastructure;
using PosAgent.Core.Logging;
using PosAgent.Core.Outbox;
using PosAgent.Core.Scheduling;
using PosAgent.Core.Settings;
using PosAgent.Core.Upload;
using Serilog;

namespace PosAgent.App;

public partial class App : Application
{
    private AppPaths _paths = null!;
    private SettingsStore _settingsStore = null!;
    private OutboxStore? _outbox;
    private PosApiClient? _api;
    private SyncService? _sync;
    private InMemoryLogSink _sink = null!;
    private TrayService? _tray;
    private DialogService _dialogs = null!;
    private MainViewModel? _viewModel;
    private MainWindow? _mainWindow;
    private SingleInstance? _singleInstance;
    private bool _isExiting;
    private bool _disposed;
    private bool _trayHintShown;
    private bool _startMinimized;
    private AgentStatus _lastTrayStatus = AgentStatus.NotConfigured;
    private DemoApiServer? _demoServer;

    protected override void OnStartup(StartupEventArgs e)
    {
        base.OnStartup(e);

        _startMinimized = HasFlag(e.Args, "--minimized");
        var demoMode = HasFlag(e.Args, "--demo");
        var demoReset = HasFlag(e.Args, "--demo-reset");
        var skipSetup = demoMode || HasFlag(e.Args, "--skip-setup");

        var dataDirectory = GetOption(e.Args, "--data");
        if (demoMode && string.IsNullOrWhiteSpace(dataDirectory))
        {
            dataDirectory = DemoProfile.DefaultDataDirectory;
        }

        if (!string.IsNullOrWhiteSpace(dataDirectory))
        {
            if (demoReset && demoMode)
            {
                try
                {
                    if (Directory.Exists(dataDirectory))
                    {
                        Directory.Delete(dataDirectory, recursive: true);
                    }
                }
                catch
                {
                    // Каталог может быть занят предыдущим экземпляром.
                }
            }

            Environment.SetEnvironmentVariable(AppPaths.DataDirEnvironmentVariable, dataDirectory);
        }

        _singleInstance = new SingleInstance();
        if (!_singleInstance.TryAcquire())
        {
            // Повторный запуск из автозапуска (--minimized) не должен
            // разворачивать окно уже работающего агента.
            if (!_startMinimized)
            {
                _singleInstance.SignalExisting();
            }

            Shutdown();
            return;
        }

        _singleInstance.StartListening();
        _singleInstance.ActivationRequested += ShowMainWindow;
        RegisterExceptionHandlers();

        _paths = AppPaths.CreateDefault();
        _sink = new InMemoryLogSink(5000);
        _settingsStore = new SettingsStore(_paths);

        string? demoSettingsDescription = null;
        if (demoMode)
        {
            try
            {
                _demoServer = new DemoApiServer();
            }
            catch (Exception ex)
            {
                // Запасной вариант: внешняя заглушка на 5099.
                _demoServer = null;
                Serilog.Log.Warning(ex, "Не удалось поднять встроенный демо-сервер");
            }

            var source = DemoProfile.FindSource(GetOption(e.Args, "--demo-folder"));
            var previous = _settingsStore.Load(out _);
            var demo = DemoProfile.Create(
                _demoServer?.BaseUrl ?? "http://127.0.0.1:5099",
                _demoServer?.ApiKey ?? "demo-key",
                source.Folder,
                source.Pattern,
                previous.InstallId);

            _settingsStore.Save(demo);
            _startMinimized = false;
            demoSettingsDescription = $"сервер {demo.Connection.BaseUrl}, папка {source.Folder}";
        }

        var isNewConfig = !File.Exists(_paths.ConfigFile);
        var settings = _settingsStore.Load(out var warning);
        if (isNewConfig)
        {
            // Первый запуск: фиксируем точку отсчёта, чтобы не импортировать старые выгрузки.
            if (string.IsNullOrWhiteSpace(settings.Source.ImportFrom) && !demoMode)
            {
                settings.Source.ImportFrom = DateTime.Now.ToString("yyyy-MM-ddTHH:mm:ss");
            }

            _settingsStore.Save(settings);
        }

        LogSetup.Configure(_paths, settings.App.LogRetentionDays, settings.App.LogLevel, _sink);

        Log.Information("Запуск {Product} {Version}", AppInfo.ProductName, AppInfo.Version);
        Log.Information("Каталог данных: {DataDirectory}", _paths.DataDirectory);
        if (!string.IsNullOrWhiteSpace(settings.Source.ImportFrom))
        {
            Log.Information("Начало импорта: {ImportFrom} (файлы старше не разбираются)", settings.Source.ImportFrom);
        }
        if (demoMode)
        {
            Log.Information(
                "Демо-режим: {Description}. Мастер настройки пропущен",
                demoSettingsDescription);
        }
        if (!string.IsNullOrWhiteSpace(warning))
        {
            Log.Warning("{Warning}", warning);
        }

        try
        {
            _outbox = new OutboxStore(_paths.DatabaseFile);
            _outbox.Initialize();
        }
        catch (Exception ex)
        {
            Log.Fatal(ex, "Не удалось открыть локальную базу {Database}", _paths.DatabaseFile);
            MessageBox.Show(
                $"Не удалось открыть локальную базу данных агента.\n\n{_paths.DatabaseFile}\n\n{ex.Message}",
                "Агент сбора продаж DoKa",
                MessageBoxButton.OK,
                MessageBoxImage.Error);
            Shutdown(1);
            return;
        }

        _api = new PosApiClient();
        _sync = new SyncService(_paths, _settingsStore, _outbox, _api, Log.Logger);
        _dialogs = new DialogService();
        _tray = new TrayService();
        _viewModel = new MainViewModel(_sync, _settingsStore, _paths, _outbox, _dialogs, _sink, Dispatcher);

        _viewModel.SnapshotUpdated += OnSnapshotUpdated;
        _tray.OpenRequested += ShowMainWindow;
        _tray.SyncRequested += () => Dispatcher.BeginInvoke(new Action(() =>
        {
            if (_viewModel is not null)
            {
                _ = _viewModel.SyncNowCommand.ExecuteAsync(null);
            }
        }));
        _tray.PauseRequested += () => Dispatcher.BeginInvoke(new Action(() =>
        {
            if (_viewModel is not null)
            {
                _ = _viewModel.TogglePauseCommand.ExecuteAsync(null);
            }
        }));
        _tray.LogsRequested += () => _dialogs.OpenFolder(_paths.LogDirectory);
        _tray.ExitRequested += () => _ = ExitAsync();

        _mainWindow = new MainWindow(_viewModel);
        MainWindow = _mainWindow;
        _mainWindow.Closing += OnMainWindowClosing;

        try
        {
            _mainWindow.Icon = IconFactory.CreateImageSource(System.Drawing.Color.FromArgb(47, 111, 237));
        }
        catch
        {
            // Иконка окна не критична.
        }

        if (!SettingsValidator.IsReady(settings))
        {
            if (skipSetup)
            {
                Log.Warning("Настройки неполные, но мастер пропущен (флаг --skip-setup/--demo)");
                _startMinimized = false;
            }
            else
            {
                Log.Information("Настройки неполные — открыт мастер первичной настройки");
                var wizard = new FirstRunWindow(_settingsStore, _sync, _dialogs);
                var result = wizard.ShowDialog();
                if (result == true)
                {
                    var updated = _settingsStore.Load(out _);
                    _sync.ApplySettings(updated);
                    _viewModel.Settings.Load();
                    _ = _viewModel.RefreshAsync();

                    if (wizard.RunFirstSyncRequested)
                    {
                        _ = _viewModel.SyncNowCommand.ExecuteAsync(null);
                    }
                }
                else
                {
                    _startMinimized = false;
                }
            }
        }

        _ = _sync.StartAsync();

        if (_startMinimized)
        {
            Log.Information("Агент запущен свёрнутым в трей");
        }
        else
        {
            _mainWindow.Show();
        }
    }

    private void OnSnapshotUpdated(SyncSnapshot snapshot)
    {
        var tooltip = $"Продажи DoKa — {snapshot.StatusText}, очередь {snapshot.PendingCount}";
        if (snapshot.LastSuccessAt is { } success)
        {
            tooltip += $", {success.ToLocalTime():HH:mm}";
        }

        _tray?.Update(snapshot.Status, tooltip, snapshot.Paused);

        if (snapshot.Status is AgentStatus.Error or AgentStatus.AuthError &&
            _lastTrayStatus != snapshot.Status &&
            !string.IsNullOrWhiteSpace(snapshot.LastError))
        {
            _tray?.ShowBalloon("Проблема с отправкой чеков", snapshot.LastError, throttle: true);
        }

        _lastTrayStatus = snapshot.Status;
    }

    private void ShowMainWindow()
    {
        if (_mainWindow is null || _isExiting)
        {
            return;
        }

        _mainWindow.Show();
        if (_mainWindow.WindowState == WindowState.Minimized)
        {
            _mainWindow.WindowState = WindowState.Normal;
        }

        _mainWindow.Activate();
        _mainWindow.Focus();
    }

    private void OnMainWindowClosing(object? sender, CancelEventArgs e)
    {
        if (_isExiting)
        {
            return;
        }

        e.Cancel = true;
        _mainWindow?.Hide();

        if (!_trayHintShown)
        {
            _trayHintShown = true;
            _tray?.ShowBalloon(
                "Агент продолжает работать",
                "Окно свёрнуто в трей. Полный выход — через меню иконки в трее.",
                throttle: false);
        }
    }

    private async Task ExitAsync()
    {
        if (_isExiting)
        {
            return;
        }

        _isExiting = true;
        Log.Information("Завершение работы агента");

        try
        {
            if (_sync is not null)
            {
                await _sync.StopAsync();
            }
        }
        catch (Exception ex)
        {
            Log.Warning(ex, "Ошибка остановки службы");
        }

        Cleanup();
        Shutdown();
    }

    private void Cleanup()
    {
        if (_disposed)
        {
            return;
        }

        _disposed = true;
        _demoServer?.Dispose();
        _tray?.Dispose();
        _viewModel?.Dispose();
        _api?.Dispose();
        _outbox?.Dispose();
        _singleInstance?.Dispose();
        LogSetup.Shutdown();
    }

    protected override void OnExit(ExitEventArgs e)
    {
        if (!_isExiting)
        {
            _isExiting = true;
            try
            {
                _sync?.StopAsync().GetAwaiter().GetResult();
            }
            catch
            {
                // Завершение уже идёт.
            }

            Cleanup();
        }

        base.OnExit(e);
    }

    private static bool HasFlag(string[] args, string flag) =>
        args.Any(argument => string.Equals(argument, flag, StringComparison.OrdinalIgnoreCase));

    private static string? GetOption(string[] args, string name)
    {
        for (var i = 0; i < args.Length - 1; i++)
        {
            if (string.Equals(args[i], name, StringComparison.OrdinalIgnoreCase))
            {
                return args[i + 1];
            }
        }

        return null;
    }

    private void RegisterExceptionHandlers()
    {
        AppDomain.CurrentDomain.UnhandledException += (_, args) =>
        {
            Log.Fatal(args.ExceptionObject as Exception, "Необработанное исключение");
        };

        TaskScheduler.UnobservedTaskException += (_, args) =>
        {
            Log.Error(args.Exception, "Необработанное исключение фоновой задачи");
            args.SetObserved();
        };

        DispatcherUnhandledException += (_, args) =>
        {
            Log.Error(args.Exception, "Необработанное исключение интерфейса");
            args.Handled = true;

            try
            {
                MessageBox.Show(
                    $"Произошла ошибка интерфейса.\n\n{args.Exception.Message}\n\nПодробности — в логе.",
                    "Агент сбора продаж DoKa",
                    MessageBoxButton.OK,
                    MessageBoxImage.Error);
            }
            catch
            {
                // Окно с ошибкой не должно ронять приложение.
            }
        };
    }
}
