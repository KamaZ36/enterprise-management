namespace PosAgent.Core.Scheduling;

public enum AgentStatus
{
    NotConfigured,
    Waiting,
    Idle,
    Running,
    Paused,
    Error,
    AuthError,
}

public sealed class SyncSnapshot
{
    public AgentStatus Status { get; init; } = AgentStatus.NotConfigured;

    public string StatusText => Status switch
    {
        AgentStatus.NotConfigured => "Не настроен",
        AgentStatus.Waiting => "Ожидание",
        AgentStatus.Idle => "Работает",
        AgentStatus.Running => "Синхронизация…",
        AgentStatus.Paused => "Пауза",
        AgentStatus.AuthError => "Неверный ключ",
        AgentStatus.Error => "Ошибка",
        _ => "—",
    };

    public DateTimeOffset UpdatedAt { get; init; } = DateTimeOffset.Now;

    public DateTimeOffset? LastSuccessAt { get; init; }

    public DateTimeOffset? LastRunAt { get; init; }

    public DateTimeOffset? NextRunAt { get; init; }

    public int PendingCount { get; init; }

    public int SentToday { get; init; }

    public int FilesToday { get; init; }

    public int RejectedCount { get; init; }

    public string? LastError { get; init; }

    public string? LastErrorDetail { get; init; }

    public string SourceName { get; init; } = string.Empty;

    public string DokaOrgId { get; init; } = string.Empty;

    public string FnNumber { get; init; } = string.Empty;

    public string InstallId { get; init; } = string.Empty;

    public string Version { get; init; } = AppInfo.Version;

    public string HostName { get; init; } = AppInfo.HostName;

    public bool Paused { get; init; }

    public bool Configured { get; init; }

    public string? ClockDriftWarning { get; init; }

    public string? DataDirectory { get; init; }
}

public sealed class DryRunResult
{
    public bool Success { get; init; }

    public string FileName { get; init; } = string.Empty;

    public string Message { get; init; } = string.Empty;

    public int Receipts { get; init; }

    public int Lines { get; init; }

    public long TotalKopecks { get; init; }

    public int NewReceipts { get; init; }

    public int Duplicates { get; init; }

    public int Warnings { get; init; }

    public DateTimeOffset? ExportedAt { get; init; }
}

public sealed class ConnectionTestResult
{
    public bool Success { get; init; }

    public string Message { get; init; } = string.Empty;

    public DateTimeOffset? ServerTime { get; init; }
}
