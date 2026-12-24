using System.Diagnostics;
using System.Runtime.InteropServices;
using System.Windows;
using System.Windows.Interop;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using Drawing = System.Drawing;

namespace PosAgent.App.Services;

/// <summary>Иконки рисуются в рантайме, чтобы не тащить бинарные ресурсы.</summary>
public static class IconFactory
{
    private const int Size = 32;

    [DllImport("user32.dll", SetLastError = true)]
    private static extern bool DestroyIcon(IntPtr handle);

    public static Drawing.Icon CreateIcon(Drawing.Color color)
    {
        using var bitmap = new Drawing.Bitmap(Size, Size);
        using (var graphics = Drawing.Graphics.FromImage(bitmap))
        {
            graphics.SmoothingMode = Drawing.Drawing2D.SmoothingMode.AntiAlias;
            graphics.Clear(Drawing.Color.Transparent);

            using var shadow = new Drawing.SolidBrush(Drawing.Color.FromArgb(60, 0, 0, 0));
            graphics.FillEllipse(shadow, 3, 4, 25, 25);

            using var brush = new Drawing.SolidBrush(color);
            graphics.FillEllipse(brush, 3, 3, 25, 25);

            using var pen = new Drawing.Pen(Drawing.Color.FromArgb(220, 255, 255, 255), 2.5f);
            graphics.DrawLine(pen, 9, 16, 14, 21);
            graphics.DrawLine(pen, 14, 21, 23, 11);
        }

        var handle = bitmap.GetHicon();
        try
        {
            using var temporary = Drawing.Icon.FromHandle(handle);
            return (Drawing.Icon)temporary.Clone();
        }
        finally
        {
            DestroyIcon(handle);
        }
    }

    public static ImageSource CreateImageSource(Drawing.Color color)
    {
        using var icon = CreateIcon(color);
        return Imaging.CreateBitmapSourceFromHIcon(
            icon.Handle,
            Int32Rect.Empty,
            BitmapSizeOptions.FromEmptyOptions());
    }
}
