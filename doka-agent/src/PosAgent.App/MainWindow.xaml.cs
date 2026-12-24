using System.Windows;
using System.Windows.Input;
using System.Windows.Threading;
using PosAgent.App.ViewModels;

namespace PosAgent.App;

public partial class MainWindow : Window
{
    private readonly MainViewModel _viewModel;

    public MainWindow(MainViewModel viewModel)
    {
        InitializeComponent();
        _viewModel = viewModel;
        DataContext = viewModel;

        viewModel.Log.ScrollToEndRequested += ScrollToEndRequested;
        Closed += (_, _) => viewModel.Log.ScrollToEndRequested -= ScrollToEndRequested;
    }

    private void ScrollToEndRequested()
    {
        Dispatcher.BeginInvoke(new Action(ScrollLogToEnd), DispatcherPriority.Background);
    }

    private void ScrollLogToEnd()
    {
        var count = LogGrid.Items.Count;
        if (count == 0)
        {
            return;
        }

        var last = LogGrid.Items[count - 1];
        if (last is not null)
        {
            LogGrid.ScrollIntoView(last);
        }
    }

    private void LogGrid_MouseDoubleClick(object sender, MouseButtonEventArgs e)
    {
        if (LogGrid.SelectedItem is LogRow row)
        {
            _viewModel.Log.ShowDetailsCommand.Execute(row);
        }
    }
}
