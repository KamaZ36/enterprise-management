using System.Windows;
using PosAgent.App.Services;
using PosAgent.Core.Scheduling;
using PosAgent.Core.Settings;

namespace PosAgent.App;

public partial class FirstRunWindow : Window
{
    private readonly SettingsStore _store;
    private readonly SyncService _sync;
    private readonly DialogService _dialogs;
    private AppSettings _settings;
    private int _step;

    public FirstRunWindow(SettingsStore store, SyncService sync, DialogService dialogs)
    {
        InitializeComponent();

        _store = store;
        _sync = sync;
        _dialogs = dialogs;
        _settings = store.Load(out _);

        TxtBaseUrl.Text = _settings.Connection.BaseUrl;
        PwdApiKey.Password = _settings.GetApiKey();
        TxtFolder.Text = _settings.Source.Folder;
        TxtPattern.Text = _settings.Source.FilePattern;
        TxtOrgId.Text = _settings.Source.ExpectedDokaOrgId;

        UpdateStep();
    }

    public bool RunFirstSyncRequested => ChkRunFirstSync.IsChecked == true;

    private void Back_Click(object sender, RoutedEventArgs e)
    {
        TxtError.Text = string.Empty;
        if (_step > 0)
        {
            _step--;
            UpdateStep();
        }
    }

    private async void Next_Click(object sender, RoutedEventArgs e)
    {
        TxtError.Text = string.Empty;

        switch (_step)
        {
            case 0:
            {
                var errors = SettingsValidator.ValidateConnection(BuildCandidate());
                if (errors.Count > 0)
                {
                    TxtError.Text = string.Join(Environment.NewLine, errors);
                    return;
                }

                if (!await TestConnectionAsync())
                {
                    return;
                }

                _step = 1;
                break;
            }

            case 1:
            {
                var errors = SettingsValidator.ValidateSource(BuildCandidate());
                if (errors.Count > 0)
                {
                    TxtError.Text = string.Join(Environment.NewLine, errors);
                    return;
                }

                _step = 2;
                break;
            }

            default:
                if (!Save())
                {
                    return;
                }

                DialogResult = true;
                Close();
                return;
        }

        UpdateStep();
    }

    private async void TestConnection_Click(object sender, RoutedEventArgs e)
    {
        TxtError.Text = string.Empty;
        var errors = SettingsValidator.ValidateConnection(BuildCandidate());
        if (errors.Count > 0)
        {
            TxtError.Text = string.Join(Environment.NewLine, errors);
            return;
        }

        await TestConnectionAsync();
    }

    private async Task<bool> TestConnectionAsync()
    {
        BtnTestConnection.IsEnabled = false;
        TxtConnectionStatus.Foreground = (System.Windows.Media.Brush)FindResource("TextMuted");
        TxtConnectionStatus.Text = "Проверяем…";

        try
        {
            var result = await _sync.TestConnectionAsync(BuildCandidate());
            TxtConnectionStatus.Foreground = (System.Windows.Media.Brush)FindResource(
                result.Success ? "TextPrimary" : "DangerText");
            TxtConnectionStatus.Text = result.Message;
            return result.Success;
        }
        catch (Exception ex)
        {
            TxtConnectionStatus.Foreground = (System.Windows.Media.Brush)FindResource("DangerText");
            TxtConnectionStatus.Text = "Ошибка: " + ex.Message;
            return false;
        }
        finally
        {
            BtnTestConnection.IsEnabled = true;
        }
    }

    private void Browse_Click(object sender, RoutedEventArgs e)
    {
        var selected = _dialogs.PickFolder(TxtFolder.Text);
        if (selected is not null)
        {
            TxtFolder.Text = selected;
        }
    }

    private void CheckFolder_Click(object sender, RoutedEventArgs e)
    {
        var folder = TxtFolder.Text.Trim();
        if (!Directory.Exists(folder))
        {
            TxtSourceStatus.Foreground = (System.Windows.Media.Brush)FindResource("DangerText");
            TxtSourceStatus.Text = "Папка не найдена.";
            return;
        }

        try
        {
            var pattern = string.IsNullOrWhiteSpace(TxtPattern.Text) ? "*.*" : TxtPattern.Text.Trim();
            var files = new DirectoryInfo(folder)
                .EnumerateFiles(pattern, SearchOption.AllDirectories)
                .OrderByDescending(file => file.LastWriteTimeUtc)
                .ToList();

            TxtSourceStatus.Foreground = (System.Windows.Media.Brush)FindResource("TextPrimary");
            TxtSourceStatus.Text = files.Count == 0
                ? $"Папка доступна, но файлов по маске «{pattern}» нет."
                : $"Папка доступна. Файлов по маске: {files.Count}. Последний: {files[0].Name} ({files[0].LastWriteTime:dd.MM.yyyy HH:mm}).";
        }
        catch (Exception ex)
        {
            TxtSourceStatus.Foreground = (System.Windows.Media.Brush)FindResource("DangerText");
            TxtSourceStatus.Text = "Не удалось прочитать папку: " + ex.Message;
        }
    }

    private void UpdateStep()
    {
        StepConnection.Visibility = _step == 0 ? Visibility.Visible : Visibility.Collapsed;
        StepSource.Visibility = _step == 1 ? Visibility.Visible : Visibility.Collapsed;
        StepDone.Visibility = _step == 2 ? Visibility.Visible : Visibility.Collapsed;

        StepTitle.Text = $"Шаг {_step + 1} из 3";
        BtnBack.Visibility = _step == 0 ? Visibility.Collapsed : Visibility.Visible;
        BtnNext.Content = _step == 2 ? "Завершить" : "Далее";

        if (_step == 2)
        {
            TxtSummaryServer.Text = TxtBaseUrl.Text.Trim();
            TxtSummaryFolder.Text = TxtFolder.Text.Trim();
        }
    }

    private bool Save()
    {
        var candidate = BuildCandidate();
        var errors = SettingsValidator.Validate(candidate);
        if (errors.Count > 0)
        {
            TxtError.Text = string.Join(Environment.NewLine, errors);
            return false;
        }

        try
        {
            _store.Save(candidate);
            _settings = candidate;

            if (candidate.App.AutoStart)
            {
                // Установщик уже прописал автозапуск в HKLM. Вторую запись
                // в HKCU не создаём, иначе при входе стартуют два процесса
                // и второй разворачивает окно первого.
                if (!AutoStartService.IsMachineWide)
                {
                    AutoStartService.Enable(candidate.App.StartMinimized, out _);
                }
            }

            return true;
        }
        catch (Exception ex)
        {
            TxtError.Text = "Не удалось сохранить настройки: " + ex.Message;
            return false;
        }
    }

    private AppSettings BuildCandidate()
    {
        var candidate = _settings.Clone();
        candidate.Connection.BaseUrl = TxtBaseUrl.Text.Trim();
        candidate.SetApiKey(PwdApiKey.Password.Trim());
        candidate.Source.Folder = TxtFolder.Text.Trim();
        candidate.Source.FilePattern = string.IsNullOrWhiteSpace(TxtPattern.Text)
            ? "Обмен_Продаж_*.xml"
            : TxtPattern.Text.Trim();
        candidate.Source.ExpectedDokaOrgId = TxtOrgId.Text.Trim();

        if (ChkSkipExisting.IsChecked == true)
        {
            if (string.IsNullOrWhiteSpace(candidate.Source.ImportFrom))
            {
                candidate.Source.ImportFrom = DateTime.Now.ToString("yyyy-MM-ddTHH:mm:ss");
            }
        }
        else
        {
            candidate.Source.ImportFrom = string.Empty;
        }

        return candidate;
    }
}
