using System.Text;

namespace PosAgent.Core.Doka;

public static class DokaIds
{
    /// <summary>
    /// Каноническая форма идентификатора: верхний регистр, только 0-9A-F.
    /// "27de7756-14ad-..." → "27DE775614AD...".
    /// </summary>
    public static string Canonical(string? raw)
    {
        if (string.IsNullOrEmpty(raw))
        {
            return string.Empty;
        }

        var builder = new StringBuilder(raw.Length);
        foreach (var ch in raw)
        {
            if (ch is >= '0' and <= '9')
            {
                builder.Append(ch);
            }
            else if (ch is >= 'a' and <= 'f')
            {
                builder.Append((char)(ch - 32));
            }
            else if (ch is >= 'A' and <= 'F')
            {
                builder.Append(ch);
            }
        }

        return builder.ToString();
    }
}
