using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using PosAgent.Core.Infrastructure;
using Serilog;

namespace PosAgent.Core.Settings;

/// <summary>Шифрование API-ключа через DPAPI (привязка к текущему пользователю Windows).</summary>
public static class SecretProtector
{
    public static string Protect(string plainText)
    {
        if (string.IsNullOrEmpty(plainText))
        {
            return string.Empty;
        }

        var bytes = Encoding.UTF8.GetBytes(plainText);
        var protectedBytes = ProtectedData.Protect(bytes, null, DataProtectionScope.CurrentUser);
        return Convert.ToBase64String(protectedBytes);
    }

    public static string Unprotect(string protectedBase64)
    {
        if (string.IsNullOrEmpty(protectedBase64))
        {
            return string.Empty;
        }

        try
        {
            var protectedBytes = Convert.FromBase64String(protectedBase64);
            var bytes = ProtectedData.Unprotect(protectedBytes, null, DataProtectionScope.CurrentUser);
            return Encoding.UTF8.GetString(bytes);
        }
        catch (Exception ex) when (ex is CryptographicException or FormatException)
        {
            // Ключ выдан другому пользователю Windows или файл повреждён.
            return string.Empty;
        }
    }
}

public static class AppSettingsExtensions
{
    public static string GetApiKey(this AppSettings settings) =>
        SecretProtector.Unprotect(settings.Connection.ApiKeyProtected);

    public static void SetApiKey(this AppSettings settings, string apiKey) =>
        settings.Connection.ApiKeyProtected = SecretProtector.Protect(apiKey);
}

/// <summary>Чтение и атомарная запись config.json.</summary>
public sealed class SettingsStore
{
    private readonly AppPaths _paths;
    private readonly object _sync = new();

    public SettingsStore(AppPaths paths)
    {
        _paths = paths;
    }

    public AppPaths Paths => _paths;

    public AppSettings Load(out string? warning)
    {
        warning = null;
        var file = _paths.ConfigFile;

        if (!File.Exists(file))
        {
            var fresh = CreateDefault();
            return fresh;
        }

        try
        {
            var json = File.ReadAllText(file, Encoding.UTF8);
            var settings = JsonSerializer.Deserialize<AppSettings>(json, SettingsJson.Options);
            if (settings is null)
            {
                throw new JsonException("Пустой конфигурационный файл.");
            }

            Normalize(settings);
            return settings;
        }
        catch (Exception ex) when (ex is JsonException or IOException or UnauthorizedAccessException)
        {
            warning = $"Файл настроек повреждён и будет заменён настройками по умолчанию: {ex.Message}";
            TryBackupBrokenConfig(file);
            return CreateDefault();
        }
    }

    public void Save(AppSettings settings)
    {
        lock (_sync)
        {
            Normalize(settings);
            _paths.EnsureDirectories();

            var json = JsonSerializer.Serialize(settings, SettingsJson.Options);
            var target = _paths.ConfigFile;
            var temp = target + ".tmp";

            File.WriteAllText(temp, json, new UTF8Encoding(encoderShouldEmitUTF8Identifier: false));

            if (File.Exists(target))
            {
                try
                {
                    File.Replace(temp, target, destinationBackupFileName: null, ignoreMetadataErrors: true);
                    return;
                }
                catch (Exception ex) when (ex is IOException or PlatformNotSupportedException)
                {
                    // Некоторые ФС не поддерживают Replace — пишем поверх.
                }
            }

            File.Move(temp, target, overwrite: true);
        }
    }

    private static AppSettings CreateDefault()
    {
        var settings = new AppSettings();
        Normalize(settings);
        return settings;
    }

    private static void Normalize(AppSettings settings)
    {
        settings.Connection ??= new ConnectionSettings();
        settings.Source ??= new SourceSettings();
        settings.Schedule ??= new ScheduleSettings();
        settings.Upload ??= new UploadSettings();
        settings.App ??= new AppOptions();

        if (string.IsNullOrWhiteSpace(settings.InstallId))
        {
            settings.InstallId = Guid.NewGuid().ToString("D");
        }

        settings.Connection.BaseUrl = (settings.Connection.BaseUrl ?? string.Empty).Trim().TrimEnd('/');
        settings.Source.Folder = (settings.Source.Folder ?? string.Empty).Trim();
        settings.Source.FilePattern = string.IsNullOrWhiteSpace(settings.Source.FilePattern)
            ? "Обмен_Продаж_*.xml"
            : settings.Source.FilePattern.Trim();
        settings.Source.ExpectedDokaOrgId = (settings.Source.ExpectedDokaOrgId ?? string.Empty).Trim();
        settings.Source.ImportFrom = (settings.Source.ImportFrom ?? string.Empty).Trim();

        if (settings.Connection.TimeoutSeconds <= 0)
        {
            settings.Connection.TimeoutSeconds = 30;
        }

        if (settings.Upload.BatchSize <= 0)
        {
            settings.Upload.BatchSize = 100;
        }

        if (settings.Schedule.RetryIntervalMinutes <= 0)
        {
            settings.Schedule.RetryIntervalMinutes = 10;
        }

        if (string.IsNullOrWhiteSpace(settings.Schedule.DailyAt))
        {
            settings.Schedule.DailyAt = "18:05";
        }

        if (string.IsNullOrWhiteSpace(settings.Schedule.RetryUntil))
        {
            settings.Schedule.RetryUntil = "23:30";
        }

        if (string.IsNullOrWhiteSpace(settings.App.LogLevel))
        {
            settings.App.LogLevel = "Information";
        }

        if (settings.App.LogRetentionDays <= 0)
        {
            settings.App.LogRetentionDays = 30;
        }
    }

    private void TryBackupBrokenConfig(string file)
    {
        try
        {
            var backup = Path.Combine(
                _paths.DataDirectory,
                $"config.bad-{DateTime.Now:yyyyMMdd-HHmmss}.json");
            File.Copy(file, backup, overwrite: true);
            File.Delete(file);
        }
        catch (Exception ex)
        {
            Log.Warning(ex, "Не удалось сохранить резервную копию повреждённого config.json");
        }
    }
}
