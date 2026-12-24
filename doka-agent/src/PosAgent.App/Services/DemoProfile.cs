using PosAgent.Core.Settings;

namespace PosAgent.App.Services;

/// <summary>Тестовый профиль для запуска с флагом --demo.</summary>
public static class DemoProfile
{
    public static string DefaultDataDirectory =>
        Path.Combine(
            Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
            "MyasnayaDerevnya",
            "PosAgent-demo");

    /// <summary>
    /// Ищет папку с реальными выгрузками: явный путь, затем DoKa_кафе/DoKa_магазин
    /// рядом с exe (вверх по дереву), затем samples с переименованными файлами.
    /// </summary>
    public static (string Folder, string Pattern) FindSource(string? explicitFolder)
    {
        if (!string.IsNullOrWhiteSpace(explicitFolder) && Directory.Exists(explicitFolder))
        {
            return (explicitFolder, "Обмен_Продаж_*.xml");
        }

        var directory = new DirectoryInfo(AppContext.BaseDirectory);
        while (directory is not null)
        {
            var cafe = Path.Combine(directory.FullName, "DoKa_кафе", "BASE");
            if (Directory.Exists(cafe))
            {
                return (cafe, "Обмен_Продаж_*.xml");
            }

            var shop = Path.Combine(directory.FullName, "DoKa_магазин", "BASE");
            if (Directory.Exists(shop))
            {
                return (shop, "Обмен_Продаж_*.xml");
            }

            var samples = Path.Combine(directory.FullName, "samples");
            if (Directory.Exists(samples) && Directory.EnumerateFiles(samples, "*.xml").Any())
            {
                return (samples, "*.xml");
            }

            directory = directory.Parent;
        }

        return (@"C:\DoKa\BASE", "Обмен_Продаж_*.xml");
    }

    public static AppSettings Create(string baseUrl, string apiKey, string sourceFolder, string filePattern, string? installId)
    {
        var settings = new AppSettings
        {
            InstallId = installId ?? string.Empty,
        };

        settings.Connection.BaseUrl = baseUrl;
        settings.Connection.TimeoutSeconds = 15;
        settings.SetApiKey(apiKey);

        settings.Source.Folder = sourceFolder;
        settings.Source.FilePattern = filePattern;
        settings.Source.ExpectedDokaOrgId = string.Empty;
        settings.Source.ImportFrom = string.Empty;

        settings.Schedule.DailyAt = "18:05";
        settings.Schedule.RetryUntil = "23:30";
        settings.Schedule.RetryIntervalMinutes = 1;
        settings.Schedule.RunOnStartup = true;

        settings.Upload.BatchSize = 100;

        settings.App.AutoStart = false;
        settings.App.StartMinimized = false;
        settings.App.LogLevel = "Debug";
        settings.App.LogRetentionDays = 7;

        return settings;
    }
}
