using System.Collections.ObjectModel;
using System.Windows;
using System.Windows.Media;
using System.Windows.Threading;
using CommunityToolkit.Mvvm.ComponentModel;
using CommunityToolkit.Mvvm.Input;
using PosAgent.App.Services;
using PosAgent.Core.Infrastructure;
using PosAgent.Core.Logging;

namespace PosAgent.App.ViewModels;

public sealed class LogRow
{
    private static readonly Brush DebugBrush = Create("#6B7280");
    private static readonly Brush InformationBrush = Create("#1F2430");
    private static readonly Brush WarningBrush = Create("#B47700");
    private static readonly Brush ErrorBrush = Create("#D64545");

    public LogRow(LogEntry entry)
    {
        Entry = entry;
    }

    public LogEntry Entry { get; }

    public string TimeText => Entry.Timestamp.ToLocalTime().ToString("HH:mm:ss");

    public string LevelText => Entry.LevelShort;

    public string Message => Entry.Message;

    public Brush LevelBrush => Entry.Level switch
    {
        "Warning" => WarningBrush,
        "Error" or "Fatal" => ErrorBrush,
        "Debug" or "Verbose" => DebugBrush,
        _ => InformationBrush,
    };

    public string Details
    {
        get
        {
            var builder = new System.Text.StringBuilder();
            builder.AppendLine($"{Entry.Timestamp.ToLocalTime():dd.MM.yyyy HH:mm:ss.fff} [{Entry.Level}]");
            builder.AppendLine(Entry.Message);
            if (Entry.Properties.Count > 0)
            {
                builder.AppendLine();
                builder.AppendLine("Свойства:");
                foreach (var (name, value) in Entry.Properties)
                {
                    builder.AppendLine($"  {name} = {value}");
                }
            }

            if (!string.IsNullOrWhiteSpace(Entry.Exception))
            {
                builder.AppendLine();
                builder.AppendLine(Entry.Exception);
            }

            return builder.ToString();
        }
    }

    private static Brush Create(string color)
    {
        var brush = new SolidColorBrush((Color)ColorConverter.ConvertFromString(color));
        brush.Freeze();
        return brush;
    }
}

public sealed partial class LogViewModel : ObservableObject, IDisposable
{
    private const int MaxRows = 5000;

    private readonly InMemoryLogSink _sink;
    private readonly DialogService _dialogs;
    private readonly AppPaths _paths;
    private readonly Dispatcher _dispatcher;
    private int _totalEntries;

    public LogViewModel(InMemoryLogSink sink, DialogService dialogs, AppPaths paths, Dispatcher dispatcher)
    {
        _sink = sink;
        _dialogs = dialogs;
        _paths = paths;
        _dispatcher = dispatcher;

        _sink.EntryAdded += OnEntryAdded;
        Refresh();
    }

    public ObservableCollection<LogRow> Rows { get; } = [];

    [ObservableProperty]
    private bool _showDebug = true;

    [ObservableProperty]
    private bool _showInformation = true;

    [ObservableProperty]
    private bool _showWarning = true;

    [ObservableProperty]
    private bool _showError = true;

    [ObservableProperty]
    private string _searchText = string.Empty;

    /// <summary>0 — сегодня, 1 — 7 дней, 2 — всё.</summary>
    [ObservableProperty]
    private int _periodIndex;

    [ObservableProperty]
    private bool _autoScroll = true;

    [ObservableProperty]
    private bool _autoRefresh = true;

    [ObservableProperty]
    private string _statusText = "Записей: 0";

    public event Action? ScrollToEndRequested;

    partial void OnShowDebugChanged(bool value) => Refresh();

    partial void OnShowInformationChanged(bool value) => Refresh();

    partial void OnShowWarningChanged(bool value) => Refresh();

    partial void OnShowErrorChanged(bool value) => Refresh();

    partial void OnPeriodIndexChanged(int value) => Refresh();

    partial void OnSearchTextChanged(string value) => Refresh();

    partial void OnAutoRefreshChanged(bool value)
    {
        if (value)
        {
            Refresh();
        }
    }

    [RelayCommand]
    private void Refresh()
    {
        var snapshot = _sink.Snapshot();
        _totalEntries = snapshot.Count;

        Rows.Clear();
        foreach (var entry in snapshot)
        {
            if (Matches(entry))
            {
                Rows.Add(new LogRow(entry));
            }
        }

        TrimRows();
        UpdateStatus();
        ScrollToEndRequested?.Invoke();
    }

    [RelayCommand]
    private void Export()
    {
        var path = _dialogs.PickSaveFile(
            $"posagent-log-{DateTime.Now:yyyyMMdd-HHmmss}.txt",
            "Текстовый файл (*.txt)|*.txt|Все файлы (*.*)|*.*");

        if (path is null)
        {
            return;
        }

        try
        {
            using var writer = new StreamWriter(path, append: false, System.Text.Encoding.UTF8);
            foreach (var row in Rows)
            {
                writer.WriteLine(
                    $"{row.Entry.Timestamp.ToLocalTime():yyyy-MM-dd HH:mm:ss.fff} [{row.LevelText}] {row.Message}");
                if (!string.IsNullOrWhiteSpace(row.Entry.Exception))
                {
                    writer.WriteLine(row.Entry.Exception);
                }
            }

            _dialogs.ShowInfo($"Лог сохранён:\n{path}");
        }
        catch (Exception ex)
        {
            _dialogs.ShowError($"Не удалось сохранить лог: {ex.Message}");
        }
    }

    [RelayCommand]
    private void OpenLogFolder() => _dialogs.OpenFolder(_paths.LogDirectory);

    [RelayCommand]
    private void ShowDetails(LogRow? row)
    {
        if (row is not null)
        {
            _dialogs.ShowInfo(row.Details);
        }
    }

    private void OnEntryAdded(LogEntry entry)
    {
        if (!AutoRefresh)
        {
            return;
        }

        _dispatcher.BeginInvoke(new Action(() =>
        {
            _totalEntries++;
            if (!Matches(entry))
            {
                UpdateStatus();
                return;
            }

            Rows.Add(new LogRow(entry));
            TrimRows();
            UpdateStatus();

            if (AutoScroll)
            {
                ScrollToEndRequested?.Invoke();
            }
        }));
    }

    private void TrimRows()
    {
        while (Rows.Count > MaxRows)
        {
            Rows.RemoveAt(0);
        }
    }

    private void UpdateStatus() =>
        StatusText = $"Показано {Rows.Count} из {_totalEntries}";

    private bool Matches(LogEntry entry)
    {
        if (entry.Level is "Debug" or "Verbose" && !ShowDebug)
        {
            return false;
        }

        if (entry.Level == "Information" && !ShowInformation)
        {
            return false;
        }

        if (entry.Level == "Warning" && !ShowWarning)
        {
            return false;
        }

        if (entry.Level is "Error" or "Fatal" && !ShowError)
        {
            return false;
        }

        if (PeriodIndex > 0)
        {
            var cutoff = PeriodIndex == 1
                ? DateTimeOffset.Now.AddDays(-7)
                : DateTimeOffset.MinValue;
            if (entry.Timestamp < cutoff)
            {
                return false;
            }
        }

        if (!string.IsNullOrWhiteSpace(SearchText))
        {
            var text = SearchText.Trim();
            var messageMatches = entry.Message.Contains(text, StringComparison.OrdinalIgnoreCase);
            var exceptionMatches = entry.Exception?.Contains(text, StringComparison.OrdinalIgnoreCase) ?? false;

            if (!messageMatches && !exceptionMatches)
            {
                return false;
            }
        }

        return true;
    }

    public void Dispose()
    {
        _sink.EntryAdded -= OnEntryAdded;
    }
}
