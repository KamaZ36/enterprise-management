using System.Globalization;
using System.Text.RegularExpressions;

namespace PosAgent.Core.Settings;

/// <summary>Проверка настроек. Возвращает список сообщений об ошибках (пусто — всё корректно).</summary>
public static partial class SettingsValidator
{
    public static readonly string[] LogLevels = ["Debug", "Information", "Warning", "Error"];

    public static IReadOnlyList<string> Validate(AppSettings settings)
    {
        var errors = new List<string>();
        errors.AddRange(ValidateConnection(settings));
        errors.AddRange(ValidateSource(settings));

        if (!TryParseTime(settings.Schedule.DailyAt, out _))
        {
            errors.Add("Время ежедневного запуска указано неверно (ожидается ЧЧ:ММ).");
        }

        if (!TryParseTime(settings.Schedule.RetryUntil, out _))
        {
            errors.Add("Время окончания догона указано неверно (ожидается ЧЧ:ММ).");
        }

        if (settings.Schedule.RetryIntervalMinutes is < 1 or > 1440)
        {
            errors.Add("Интервал догона должен быть от 1 до 1440 минут.");
        }

        if (settings.Upload.BatchSize is < 1 or > 100)
        {
            errors.Add("Размер батча должен быть от 1 до 100 чеков.");
        }

        if (settings.Connection.TimeoutSeconds is < 5 or > 300)
        {
            errors.Add("Таймаут должен быть от 5 до 300 секунд.");
        }

        if (!LogLevels.Contains(settings.App.LogLevel, StringComparer.OrdinalIgnoreCase))
        {
            errors.Add("Уровень логирования должен быть Debug, Information, Warning или Error.");
        }

        if (settings.App.LogRetentionDays is < 1 or > 3650)
        {
            errors.Add("Срок хранения логов должен быть от 1 до 3650 дней.");
        }

        return errors;
    }

    public static IReadOnlyList<string> ValidateConnection(AppSettings settings)
    {
        var errors = new List<string>();
        var url = settings.Connection.BaseUrl?.Trim() ?? string.Empty;

        if (string.IsNullOrWhiteSpace(url))
        {
            errors.Add("Адрес сервера не заполнен.");
        }
        else if (!Uri.TryCreate(url, UriKind.Absolute, out var uri))
        {
            errors.Add("Адрес сервера не является корректным URL.");
        }
        else if (uri.Scheme != Uri.UriSchemeHttps && !IsLocalHost(uri))
        {
            errors.Add("Адрес сервера должен начинаться с https:// (исключение — http://localhost).");
        }

        if (string.IsNullOrWhiteSpace(settings.GetApiKey()))
        {
            errors.Add("API-ключ не заполнен.");
        }

        return errors;
    }

    public static IReadOnlyList<string> ValidateSource(AppSettings settings)
    {
        var errors = new List<string>();
        var folder = settings.Source.Folder?.Trim() ?? string.Empty;

        if (string.IsNullOrWhiteSpace(folder))
        {
            errors.Add("Папка DoKa не указана.");
        }
        else if (!Directory.Exists(folder))
        {
            errors.Add($"Папка DoKa не найдена: {folder}");
        }

        if (string.IsNullOrWhiteSpace(settings.Source.FilePattern))
        {
            errors.Add("Маска файлов не заполнена.");
        }

        var expected = settings.Source.ExpectedDokaOrgId?.Trim() ?? string.Empty;
        if (expected.Length > 0 && !OrgIdRegex().IsMatch(expected))
        {
            errors.Add("ИДорг должен состоять из 12 цифр.");
        }

        var importFrom = settings.Source.ImportFrom?.Trim() ?? string.Empty;
        if (importFrom.Length > 0 && !TryParseImportFrom(importFrom, out _))
        {
            errors.Add("Начало импорта указано неверно (ожидается дата и время).");
        }

        return errors;
    }

    public static bool TryParseImportFrom(string? value, out DateTimeOffset moment)
    {
        moment = default;
        if (string.IsNullOrWhiteSpace(value))
        {
            return false;
        }

        var text = value.Trim();
        if (DateTimeOffset.TryParseExact(
                text,
                "yyyy-MM-ddTHH:mm:ss",
                CultureInfo.InvariantCulture,
                DateTimeStyles.AssumeLocal,
                out moment))
        {
            return true;
        }

        if (DateTime.TryParse(text, CultureInfo.CurrentCulture, DateTimeStyles.None, out var local))
        {
            moment = new DateTimeOffset(local, TimeZoneInfo.Local.GetUtcOffset(local));
            return true;
        }

        return false;
    }

    /// <summary>Настройки полны настолько, что агент может работать.</summary>
    public static bool IsReady(AppSettings settings) => Validate(settings).Count == 0;

    public static bool TryParseTime(string? value, out TimeSpan time) =>
        TimeSpan.TryParseExact(
            (value ?? string.Empty).Trim(),
            [@"h\:mm", @"hh\:mm", @"h\:mm\:ss", @"hh\:mm\:ss"],
            CultureInfo.InvariantCulture,
            out time);

    private static bool IsLocalHost(Uri uri) =>
        uri.IsLoopback ||
        string.Equals(uri.Host, "localhost", StringComparison.OrdinalIgnoreCase);

    [GeneratedRegex(@"^\d{12}$")]
    private static partial Regex OrgIdRegex();
}
