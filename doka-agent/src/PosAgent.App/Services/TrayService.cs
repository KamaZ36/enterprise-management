using System.Diagnostics;
using System.Drawing;
using Forms = System.Windows.Forms;
using PosAgent.Core.Scheduling;

namespace PosAgent.App.Services;

/// <summary>Иконка в системном трее и её меню.</summary>
public sealed class TrayService : IDisposable
{
    private readonly Forms.NotifyIcon _notifyIcon;
    private readonly Forms.ToolStripMenuItem _pauseItem;
    private readonly Icon _green;
    private readonly Icon _yellow;
    private readonly Icon _red;
    private readonly Icon _gray;
    private readonly Icon _blue;
    private DateTime _lastBalloonAt = DateTime.MinValue;

    public TrayService()
    {
        _green = IconFactory.CreateIcon(Color.FromArgb(31, 157, 85));
        _yellow = IconFactory.CreateIcon(Color.FromArgb(201, 138, 0));
        _red = IconFactory.CreateIcon(Color.FromArgb(214, 69, 69));
        _gray = IconFactory.CreateIcon(Color.FromArgb(154, 163, 175));
        _blue = IconFactory.CreateIcon(Color.FromArgb(47, 111, 237));

        var menu = new Forms.ContextMenuStrip();
        var openItem = new Forms.ToolStripMenuItem("Открыть", null, (_, _) => OpenRequested?.Invoke())
        {
            Font = new Font(menu.Font, System.Drawing.FontStyle.Bold),
        };
        var syncItem = new Forms.ToolStripMenuItem("Синхронизировать сейчас", null, (_, _) => SyncRequested?.Invoke());
        _pauseItem = new Forms.ToolStripMenuItem("Пауза", null, (_, _) => PauseRequested?.Invoke());
        var logsItem = new Forms.ToolStripMenuItem("Открыть папку логов", null, (_, _) => LogsRequested?.Invoke());
        var exitItem = new Forms.ToolStripMenuItem("Выход", null, (_, _) => ExitRequested?.Invoke());

        menu.Items.AddRange([openItem, syncItem, _pauseItem, logsItem, new Forms.ToolStripSeparator(), exitItem]);

        _notifyIcon = new Forms.NotifyIcon
        {
            Icon = _gray,
            Text = "Агент сбора продаж DoKa",
            Visible = true,
            ContextMenuStrip = menu,
        };

        _notifyIcon.DoubleClick += (_, _) => OpenRequested?.Invoke();
        _notifyIcon.MouseClick += (_, args) =>
        {
            if (args.Button == Forms.MouseButtons.Left)
            {
                OpenRequested?.Invoke();
            }
        };
    }

    public event Action? OpenRequested;

    public event Action? SyncRequested;

    public event Action? PauseRequested;

    public event Action? LogsRequested;

    public event Action? ExitRequested;

    public void Update(AgentStatus status, string tooltip, bool paused)
    {
        _notifyIcon.Icon = status switch
        {
            AgentStatus.Idle => _green,
            AgentStatus.Running => _blue,
            AgentStatus.Waiting or AgentStatus.Paused => _yellow,
            AgentStatus.Error or AgentStatus.AuthError => _red,
            _ => _gray,
        };

        // NotifyIcon.Text ограничен 63 символами.
        _notifyIcon.Text = tooltip.Length <= 63 ? tooltip : tooltip[..60] + "…";
        _pauseItem.Text = paused ? "Продолжить" : "Пауза";
    }

    /// <summary>Всплывающее уведомление. Для ошибок — не чаще раза в час.</summary>
    public void ShowBalloon(string title, string text, bool throttle = true)
    {
        if (throttle && DateTime.UtcNow - _lastBalloonAt < TimeSpan.FromHours(1))
        {
            return;
        }

        _lastBalloonAt = DateTime.UtcNow;
        try
        {
            _notifyIcon.ShowBalloonTip(6000, title, text, Forms.ToolTipIcon.Warning);
        }
        catch
        {
            // Уведомления могут быть отключены политикой Windows.
        }
    }

    public void Dispose()
    {
        _notifyIcon.Visible = false;
        _notifyIcon.Dispose();
        _green.Dispose();
        _yellow.Dispose();
        _red.Dispose();
        _gray.Dispose();
        _blue.Dispose();
    }

    public static void OpenFolder(string path)
    {
        try
        {
            if (Directory.Exists(path))
            {
                Process.Start(new ProcessStartInfo("explorer.exe", $"\"{path}\"") { UseShellExecute = true });
            }
        }
        catch
        {
            // Проводник недоступен — не критично.
        }
    }
}
