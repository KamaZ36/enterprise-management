using System.Reflection;

namespace PosAgent.Core;

/// <summary>Сведения о приложении, которые попадают в heartbeat и диагностику.</summary>
public static class AppInfo
{
    public const string ProductName = "Myasnaya Derevnya PosAgent";

    public static string Version { get; } = ResolveVersion();

    public static string HostName { get; } = Environment.MachineName;

    private static string ResolveVersion()
    {
        var assembly = typeof(AppInfo).Assembly;
        var informational = assembly.GetCustomAttribute<AssemblyInformationalVersionAttribute>()?.InformationalVersion;
        if (!string.IsNullOrWhiteSpace(informational))
        {
            // Убираем суффикс сборки вида "+a1b2c3d4".
            var plus = informational.IndexOf('+');
            return plus > 0 ? informational[..plus] : informational;
        }

        return assembly.GetName().Version?.ToString(3) ?? "1.0.0";
    }
}
