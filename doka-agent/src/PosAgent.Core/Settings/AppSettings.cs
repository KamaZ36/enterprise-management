using System.Text.Json;
using System.Text.Json.Serialization;

namespace PosAgent.Core.Settings;

public sealed class AppSettings
{
    public int SchemaVersion { get; set; } = 1;

    public ConnectionSettings Connection { get; set; } = new();

    public SourceSettings Source { get; set; } = new();

    public ScheduleSettings Schedule { get; set; } = new();

    public UploadSettings Upload { get; set; } = new();

    public AppOptions App { get; set; } = new();

    public string InstallId { get; set; } = string.Empty;

    public AppSettings Clone() => JsonSerializer.Deserialize<AppSettings>(JsonSerializer.Serialize(this)) ?? new AppSettings();
}

public sealed class ConnectionSettings
{
    public string BaseUrl { get; set; } = string.Empty;

    /// <summary>API-ключ, зашифрованный через DPAPI (Base64).</summary>
    public string ApiKeyProtected { get; set; } = string.Empty;

    public int TimeoutSeconds { get; set; } = 30;
}

public sealed class SourceSettings
{
    public string Folder { get; set; } = @"C:\DoKa\BASE";

    public string FilePattern { get; set; } = "Обмен_Продаж_*.xml";

    /// <summary>Пусто — автоопределение по файлу (с предупреждением в логе).</summary>
    public string ExpectedDokaOrgId { get; set; } = string.Empty;

    /// <summary>
    /// Начало импорта: файлы, изменённые раньше этого момента, не разбираются.
    /// Пусто — импортируются все найденные файлы. Формат: yyyy-MM-ddTHH:mm:ss (локальное время).
    /// </summary>
    public string ImportFrom { get; set; } = string.Empty;
}

public sealed class ScheduleSettings
{
    public string DailyAt { get; set; } = "18:05";

    public string RetryUntil { get; set; } = "23:30";

    public int RetryIntervalMinutes { get; set; } = 10;

    public bool RunOnStartup { get; set; } = true;
}

public sealed class UploadSettings
{
    public int BatchSize { get; set; } = 100;
}

public sealed class AppOptions
{
    public bool AutoStart { get; set; } = true;

    public bool StartMinimized { get; set; } = true;

    public string LogLevel { get; set; } = "Information";

    public int LogRetentionDays { get; set; } = 30;
}

internal static class SettingsJson
{
    public static readonly JsonSerializerOptions Options = new()
    {
        PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
        WriteIndented = true,
        PropertyNameCaseInsensitive = true,
        ReadCommentHandling = JsonCommentHandling.Skip,
        AllowTrailingCommas = true,
        DefaultIgnoreCondition = JsonIgnoreCondition.Never,
    };
}
