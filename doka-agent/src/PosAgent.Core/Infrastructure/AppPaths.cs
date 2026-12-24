namespace PosAgent.Core.Infrastructure;

/// <summary>
/// Пути к данным приложения. По умолчанию — %ProgramData%\MyasnayaDerevnya\PosAgent.
/// Если каталог недоступен для записи (например, при запуске из-под ограниченной учётки),
/// используется %LOCALAPPDATA%\MyasnayaDerevnya\PosAgent.
/// </summary>
public sealed class AppPaths
{
    public const string DataDirEnvironmentVariable = "POSAGENT_DATA_DIR";

    public AppPaths(string dataDirectory)
    {
        if (string.IsNullOrWhiteSpace(dataDirectory))
        {
            throw new ArgumentException("Каталог данных не задан.", nameof(dataDirectory));
        }

        DataDirectory = Path.GetFullPath(dataDirectory);
    }

    public string DataDirectory { get; }

    public string ConfigFile => Path.Combine(DataDirectory, "config.json");

    public string DatabaseFile => Path.Combine(DataDirectory, "state.db");

    public string LogDirectory => Path.Combine(DataDirectory, "logs");

    public string DiagnosticsDirectory => Path.Combine(DataDirectory, "diagnostics");

    public static AppPaths CreateDefault()
    {
        var overridden = Environment.GetEnvironmentVariable(DataDirEnvironmentVariable);
        if (!string.IsNullOrWhiteSpace(overridden))
        {
            var path = new AppPaths(overridden);
            path.EnsureDirectories();
            return path;
        }

        var programData = Environment.GetFolderPath(Environment.SpecialFolder.CommonApplicationData);
        var primary = Path.Combine(programData, "MyasnayaDerevnya", "PosAgent");
        if (TryPrepare(primary))
        {
            return new AppPaths(primary);
        }

        var localData = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
        var fallback = Path.Combine(localData, "MyasnayaDerevnya", "PosAgent");
        var local = new AppPaths(fallback);
        local.EnsureDirectories();
        return local;
    }

    public void EnsureDirectories()
    {
        Directory.CreateDirectory(DataDirectory);
        Directory.CreateDirectory(LogDirectory);
    }

    private static bool TryPrepare(string directory)
    {
        try
        {
            Directory.CreateDirectory(directory);
            var probe = Path.Combine(directory, ".write-probe");
            File.WriteAllText(probe, "ok");
            File.Delete(probe);
            return true;
        }
        catch
        {
            return false;
        }
    }
}
