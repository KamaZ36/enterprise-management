using Serilog;
using Serilog.Core;
using PosAgent.Core.Infrastructure;
using Serilog.Events;

namespace PosAgent.Core.Logging;

public sealed class LogEntry
{
    public required DateTimeOffset Timestamp { get; init; }

    public required string Level { get; init; }

    public required string Message { get; init; }

    public string? Exception { get; init; }

    public IReadOnlyDictionary<string, string> Properties { get; init; } =
        new Dictionary<string, string>();

    public string LevelShort => Level switch
    {
        "Verbose" => "VRB",
        "Debug" => "DBG",
        "Information" => "INF",
        "Warning" => "WRN",
        "Error" => "ERR",
        "Fatal" => "FTL",
        _ => Level,
    };
}

/// <summary>Кольцевой буфер последних событий для вкладки «Лог».</summary>
public sealed class InMemoryLogSink : ILogEventSink
{
    private readonly int _capacity;
    private readonly List<LogEntry> _entries;
    private readonly object _sync = new();

    public InMemoryLogSink(int capacity = 5000)
    {
        _capacity = Math.Max(100, capacity);
        _entries = new List<LogEntry>(_capacity);
    }

    public event Action<LogEntry>? EntryAdded;

    public void Emit(LogEvent logEvent)
    {
        var properties = new Dictionary<string, string>(StringComparer.Ordinal);
        foreach (var (name, value) in logEvent.Properties)
        {
            properties[name] = value.ToString();
        }

        var entry = new LogEntry
        {
            Timestamp = logEvent.Timestamp,
            Level = logEvent.Level.ToString(),
            Message = logEvent.RenderMessage(),
            Exception = logEvent.Exception?.ToString(),
            Properties = properties,
        };

        lock (_sync)
        {
            if (_entries.Count >= _capacity)
            {
                _entries.RemoveRange(0, _entries.Count - _capacity + 1);
            }

            _entries.Add(entry);
        }

        try
        {
            EntryAdded?.Invoke(entry);
        }
        catch
        {
            // Подписчик UI не должен ломать логирование.
        }
    }

    public IReadOnlyList<LogEntry> Snapshot()
    {
        lock (_sync)
        {
            return _entries.ToArray();
        }
    }

    public void Clear()
    {
        lock (_sync)
        {
            _entries.Clear();
        }
    }
}

public static class LogSetup
{
    public static LoggingLevelSwitch LevelSwitch { get; } = new(LogEventLevel.Information);

    public static bool TryParseLevel(string? value, out LogEventLevel level)
    {
        switch ((value ?? string.Empty).Trim().ToLowerInvariant())
        {
            case "debug":
            case "verbose":
                level = LogEventLevel.Debug;
                return true;
            case "information":
            case "info":
                level = LogEventLevel.Information;
                return true;
            case "warning":
            case "warn":
                level = LogEventLevel.Warning;
                return true;
            case "error":
                level = LogEventLevel.Error;
                return true;
            default:
                level = LogEventLevel.Information;
                return false;
        }
    }

    /// <summary>Настраивает глобальный логгер: файл с суточной ротацией + кольцевой буфер для UI.</summary>
    public static void Configure(AppPaths paths, int retentionDays, string level, InMemoryLogSink sink)
    {
        paths.EnsureDirectories();
        TryParseLevel(level, out var parsedLevel);
        LevelSwitch.MinimumLevel = parsedLevel;

        Log.Logger = new LoggerConfiguration()
            .MinimumLevel.ControlledBy(LevelSwitch)
            .Enrich.FromLogContext()
            .WriteTo.Sink(sink)
            .WriteTo.File(
                Path.Combine(paths.LogDirectory, "agent-.log"),
                rollingInterval: RollingInterval.Day,
                retainedFileCountLimit: Math.Clamp(retentionDays, 1, 3650),
                fileSizeLimitBytes: 50 * 1024 * 1024,
                rollOnFileSizeLimit: true,
                shared: false,
                flushToDiskInterval: TimeSpan.FromSeconds(2),
                encoding: new System.Text.UTF8Encoding(encoderShouldEmitUTF8Identifier: false),
                outputTemplate: "{Timestamp:yyyy-MM-dd HH:mm:ss.fff zzz} [{Level:u3}] {Message:lj}{NewLine}{Exception}")
            .CreateLogger();
    }

    public static void SetLevel(string level)
    {
        if (TryParseLevel(level, out var parsed))
        {
            LevelSwitch.MinimumLevel = parsed;
        }
    }

    public static void Shutdown() => Log.CloseAndFlush();
}
