using System.Threading;
using System.Windows;

namespace PosAgent.App.Services;

/// <summary>Single-instance через именованный мьютекс; повторный запуск фокусирует окно.</summary>
public sealed class SingleInstance : IDisposable
{
    private readonly string _mutexName;
    private readonly string _eventName;
    private Mutex? _mutex;
    private EventWaitHandle? _showEvent;
    private CancellationTokenSource? _cts;
    private bool _owned;

    public SingleInstance(string mutexName = @"Global\MyasnayaDerevnya.PosAgent")
    {
        _mutexName = mutexName;
        _eventName = mutexName + ".Show";
    }

    public event Action? ActivationRequested;

    public bool TryAcquire()
    {
        try
        {
            _mutex = new Mutex(initiallyOwned: true, _mutexName, out _owned);
        }
        catch (UnauthorizedAccessException)
        {
            // Global-объект недоступен — переходим на сессионный.
            var localName = _mutexName.Replace(@"Global\", @"Local\", StringComparison.Ordinal);
            _mutex = new Mutex(initiallyOwned: true, localName, out _owned);
        }

        return _owned;
    }

    /// <summary>Сообщает уже запущенному экземпляру «покажи окно» и завершается.</summary>
    public void SignalExisting()
    {
        try
        {
            if (EventWaitHandle.TryOpenExisting(_eventName, out var handle))
            {
                using (handle)
                {
                    handle.Set();
                }

                return;
            }

            var local = _eventName.Replace(@"Global\", @"Local\", StringComparison.Ordinal);
            if (EventWaitHandle.TryOpenExisting(local, out var localHandle))
            {
                using (localHandle)
                {
                    localHandle.Set();
                }
            }
        }
        catch
        {
            // Ничего страшного: пользователь запустит окно вручную.
        }
    }

    public void StartListening()
    {
        _showEvent = new EventWaitHandle(false, EventResetMode.AutoReset, _eventName);
        _cts = new CancellationTokenSource();

        var token = _cts.Token;
        var handle = _showEvent;
        _ = Task.Run(() =>
        {
            var waitHandles = new WaitHandle[] { handle, token.WaitHandle };
            while (!token.IsCancellationRequested)
            {
                var index = WaitHandle.WaitAny(waitHandles);
                if (index == 0)
                {
                    Application.Current?.Dispatcher.BeginInvoke(new Action(() => ActivationRequested?.Invoke()));
                }
                else
                {
                    break;
                }
            }
        }, token);
    }

    public void Dispose()
    {
        _cts?.Cancel();
        _cts?.Dispose();
        _showEvent?.Dispose();

        if (_mutex is not null)
        {
            try
            {
                if (_owned)
                {
                    _mutex.ReleaseMutex();
                }
            }
            catch
            {
                // Мьютекс мог быть освобождён при завершении процесса.
            }

            _mutex.Dispose();
        }

        _mutex = null;
        _owned = false;
    }
}
