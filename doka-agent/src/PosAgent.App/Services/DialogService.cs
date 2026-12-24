using System.Diagnostics;
using System.Windows;
using Microsoft.Win32;

namespace PosAgent.App.Services;

public sealed class DialogService
{
    private const string Title = "Агент сбора продаж DoKa";

    public string? PickFolder(string? initial)
    {
        var dialog = new OpenFolderDialog
        {
            Title = "Выберите папку выгрузки DoKa",
            Multiselect = false,
        };

        if (!string.IsNullOrWhiteSpace(initial) && Directory.Exists(initial))
        {
            dialog.InitialDirectory = initial;
        }

        return dialog.ShowDialog() == true ? dialog.FolderName : null;
    }

    public string? PickSaveFile(string defaultFileName, string filter)
    {
        var dialog = new SaveFileDialog
        {
            FileName = defaultFileName,
            Filter = filter,
            AddExtension = true,
            OverwritePrompt = true,
            Title = Title,
        };

        return dialog.ShowDialog() == true ? dialog.FileName : null;
    }

    public void ShowInfo(string message) => Show(message, MessageBoxImage.Information);

    public void ShowWarning(string message) => Show(message, MessageBoxImage.Warning);

    public void ShowError(string message) => Show(message, MessageBoxImage.Error);

    public bool Confirm(string message) =>
        MessageBox.Show(Owner, message, Title, MessageBoxButton.YesNo, MessageBoxImage.Question) == MessageBoxResult.Yes;

    public void OpenFolder(string path) => TrayService.OpenFolder(path);

    public void OpenFile(string path)
    {
        try
        {
            Process.Start(new ProcessStartInfo(path) { UseShellExecute = true });
        }
        catch (Exception ex)
        {
            ShowError($"Не удалось открыть файл: {ex.Message}");
        }
    }

    private static Window? Owner => Application.Current?.MainWindow is { IsLoaded: true } window ? window : null;

    private static void Show(string message, MessageBoxImage icon)
    {
        var owner = Owner;
        if (owner is null)
        {
            MessageBox.Show(message, Title, MessageBoxButton.OK, icon);
        }
        else
        {
            MessageBox.Show(owner, message, Title, MessageBoxButton.OK, icon);
        }
    }
}
