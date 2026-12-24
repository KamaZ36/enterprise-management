using Microsoft.Win32;
using System.Diagnostics;

namespace PosAgent.App.Services;

/// <summary>
/// Автозапуск через HKCU\...\Run (не требует прав администратора).
/// Установщик может дополнительно прописать HKLM — тогда автозапуск общий для всех учёток.
/// </summary>
public static class AutoStartService
{
    private const string RunKeyPath = @"Software\Microsoft\Windows\CurrentVersion\Run";
    private const string MachineRunKeyPath = @"Software\Microsoft\Windows\CurrentVersion\Run";
    private const string ValueName = "MyasnayaDerevnya.PosAgent";

    public static string ExecutablePath
    {
        get
        {
            var process = Environment.ProcessPath;
            if (process is not null &&
                !string.Equals(Path.GetFileName(process), "dotnet.exe", StringComparison.OrdinalIgnoreCase))
            {
                return process;
            }

            var local = Path.Combine(AppContext.BaseDirectory, "PosAgent.App.exe");
            return File.Exists(local) ? local : process ?? string.Empty;
        }
    }

    public static string? UserCommand
    {
        get
        {
            try
            {
                using var key = Registry.CurrentUser.OpenSubKey(RunKeyPath);
                return key?.GetValue(ValueName) as string;
            }
            catch
            {
                return null;
            }
        }
    }

    public static string? MachineCommand
    {
        get
        {
            try
            {
                using var key = Registry.LocalMachine.OpenSubKey(MachineRunKeyPath);
                return key?.GetValue(ValueName) as string;
            }
            catch
            {
                return null;
            }
        }
    }

    public static bool IsEnabled => UserCommand is not null || MachineCommand is not null;

    public static bool IsMachineWide => MachineCommand is not null;

    public static bool Enable(bool minimized, out string? error)
    {
        error = null;
        try
        {
            using var key = Registry.CurrentUser.CreateSubKey(RunKeyPath, writable: true);
            var arguments = minimized ? " --minimized" : string.Empty;
            key.SetValue(ValueName, $"\"{ExecutablePath}\"{arguments}");
            return true;
        }
        catch (Exception ex)
        {
            error = ex.Message;
            return false;
        }
    }

    public static bool Disable(out string? error)
    {
        error = null;
        try
        {
            using var key = Registry.CurrentUser.OpenSubKey(RunKeyPath, writable: true);
            key?.DeleteValue(ValueName, throwOnMissingValue: false);
        }
        catch (Exception ex)
        {
            error = ex.Message;
        }

        try
        {
            using var key = Registry.LocalMachine.OpenSubKey(MachineRunKeyPath, writable: true);
            key?.DeleteValue(ValueName, throwOnMissingValue: false);
        }
        catch (Exception ex)
        {
            error ??= "Не удалось убрать общий автозапуск (нужны права администратора): " + ex.Message;
        }

        return error is null;
    }

    public static void RestartFromTray()
    {
        try
        {
            Process.Start(new ProcessStartInfo(ExecutablePath, "--minimized")
            {
                UseShellExecute = true,
            });
        }
        catch
        {
            // Автозапуск перезапустит агент при следующем входе.
        }
    }
}
