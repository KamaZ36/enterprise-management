using System.Globalization;

namespace PosAgent.Core.Doka;

/// <summary>Разбор значений DoKa: десятичная запятая, копейки, локальные дата/время.</summary>
public static class DokaValueParser
{
    private static readonly string[] DateFormats = ["dd.MM.yyyy", "d.M.yyyy"];
    private static readonly string[] TimeFormats = [@"h\:mm\:ss", @"hh\:mm\:ss", @"h\:mm", @"hh\:mm"];

    public static decimal ParseDecimal(string? value)
    {
        if (string.IsNullOrWhiteSpace(value))
        {
            return 0m;
        }

        var prepared = value.Trim()
            .Replace('\u00A0', ' ')
            .Replace(" ", string.Empty)
            .Replace(',', '.');

        if (decimal.TryParse(prepared, NumberStyles.Number, CultureInfo.InvariantCulture, out var result))
        {
            return result;
        }

        throw new FormatException($"Не удалось разобрать число: «{value}».");
    }

    public static long ToKopecks(decimal rubles) =>
        (long)decimal.Round(rubles * 100m, 0, MidpointRounding.AwayFromZero);

    public static long ParseKopecks(string? value) => ToKopecks(ParseDecimal(value));

    /// <summary>Количество без потери точности и без хвостовых нулей: 0,512 → "0.512".</summary>
    public static string FormatQuantity(decimal quantity) =>
        quantity.ToString("0.############################", CultureInfo.InvariantCulture);

    public static DateTimeOffset ParseLocalDateTime(string? date, string? time, TimeZoneInfo timeZone)
    {
        if (!DateTime.TryParseExact(
                (date ?? string.Empty).Trim(),
                DateFormats,
                CultureInfo.InvariantCulture,
                DateTimeStyles.None,
                out var day))
        {
            throw new FormatException($"Не удалось разобрать дату «{date}».");
        }

        var timeText = (time ?? string.Empty).Trim();
        if (!TimeSpan.TryParseExact(timeText, TimeFormats, CultureInfo.InvariantCulture, out var clock))
        {
            throw new FormatException($"Не удалось разобрать время «{time}».");
        }

        var local = day.Date + clock;
        var offset = timeZone.GetUtcOffset(local);
        return new DateTimeOffset(local, offset);
    }

    public static TimeSpan ParseClock(string value)
    {
        if (!TimeSpan.TryParseExact(value.Trim(), [@"h\:mm", @"hh\:mm", @"h\:mm\:ss", @"hh\:mm\:ss"], CultureInfo.InvariantCulture, out var clock))
        {
            throw new FormatException($"Не удалось разобрать время «{value}».");
        }

        return clock;
    }
}
