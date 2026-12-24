using System.Net;
using System.Net.Sockets;
using System.Text;
using System.Text.Json;

namespace PosAgent.App.Services;

/// <summary>
/// Встроенная заглушка бэкенда для режима <c>--demo</c>: принимает чеки и heartbeat,
/// отвечает 200 и считает статистику. Работает на loopback, без прав администратора
/// и без URL ACL (обычный TcpListener).
/// </summary>
public sealed class DemoApiServer : IDisposable
{
    private readonly TcpListener _listener;
    private readonly CancellationTokenSource _cts = new();
    private readonly Task _loop;
    private int _batches;
    private int _receipts;
    private int _heartbeats;
    private bool _disposed;

    public DemoApiServer()
    {
        _listener = new TcpListener(IPAddress.Loopback, 0);
        _listener.Start();
        Port = ((IPEndPoint)_listener.LocalEndpoint).Port;
        _loop = Task.Run(() => AcceptLoopAsync(_cts.Token));
    }

    public int Port { get; }

    public string BaseUrl => $"http://127.0.0.1:{Port}";

    public string ApiKey => "demo-key";

    public int Batches => Volatile.Read(ref _batches);

    public int Receipts => Volatile.Read(ref _receipts);

    public int Heartbeats => Volatile.Read(ref _heartbeats);

    private async Task AcceptLoopAsync(CancellationToken ct)
    {
        while (!ct.IsCancellationRequested)
        {
            TcpClient client;
            try
            {
                client = await _listener.AcceptTcpClientAsync(ct);
            }
            catch (OperationCanceledException)
            {
                break;
            }
            catch (ObjectDisposedException)
            {
                break;
            }
            catch (SocketException)
            {
                continue;
            }

            _ = Task.Run(() => HandleAsync(client, ct), CancellationToken.None);
        }
    }

    private async Task HandleAsync(TcpClient client, CancellationToken ct)
    {
        using (client)
        {
            try
            {
                client.NoDelay = true;
                var stream = client.GetStream();
                var (requestLine, body) = await ReadRequestAsync(stream, ct);
                if (requestLine is null)
                {
                    return;
                }

                var path = ParsePath(requestLine);

                if (path.EndsWith("/receipts", StringComparison.OrdinalIgnoreCase))
                {
                    var json = BuildBatchResponse(body);
                    Interlocked.Increment(ref _batches);
                    await WriteResponseAsync(stream, 200, json, ct);
                    return;
                }

                if (path.EndsWith("/heartbeat", StringComparison.OrdinalIgnoreCase))
                {
                    Interlocked.Increment(ref _heartbeats);
                    var json = $$"""{"server_time":"{{DateTimeOffset.Now:O}}","status":"ok"}""";
                    await WriteResponseAsync(stream, 200, json, ct);
                    return;
                }

                if (path is "/" or "/status")
                {
                    var text = $"PosAgent demo server\nbatches: {Batches}\nreceipts: {Receipts}\nheartbeats: {Heartbeats}\n";
                    await WriteResponseAsync(stream, 200, text, ct, "text/plain; charset=utf-8");
                    return;
                }

                await WriteResponseAsync(stream, 404, """{"detail":"not found"}""", ct);
            }
            catch (Exception ex) when (ex is IOException or SocketException or OperationCanceledException or JsonException)
            {
                // Клиент мог отключиться — для демо это не ошибка.
            }
        }
    }

    private string BuildBatchResponse(byte[] body)
    {
        var builder = new StringBuilder();
        builder.Append("""{"server_time":""")
            .Append(JsonSerializer.Serialize(DateTimeOffset.Now))
            .Append(",\"batch_id\":\"")
            .Append(Guid.NewGuid())
            .Append("\",\"results\":[");

        var first = true;
        var count = 0;

        try
        {
            using var document = JsonDocument.Parse(body);
            if (document.RootElement.TryGetProperty("receipts", out var receipts) &&
                receipts.ValueKind == JsonValueKind.Array)
            {
                foreach (var receipt in receipts.EnumerateArray())
                {
                    var guid = receipt.TryGetProperty("guid", out var value) ? value.GetString() : null;
                    if (string.IsNullOrWhiteSpace(guid))
                    {
                        continue;
                    }

                    if (!first)
                    {
                        builder.Append(',');
                    }

                    first = false;
                    count++;
                    builder.Append("""{"guid":""")
                        .Append(JsonSerializer.Serialize(guid))
                        .Append(""","status":"posted"}""");
                }
            }
        }
        catch (JsonException)
        {
            // Пустой или битый пакет — вернём пустой список результатов.
        }

        builder.Append("]}");
        Interlocked.Add(ref _receipts, count);
        return builder.ToString();
    }

    private static async Task<(string? RequestLine, byte[] Body)> ReadRequestAsync(
        NetworkStream stream,
        CancellationToken ct)
    {
        using var buffer = new MemoryStream();
        var chunk = new byte[8192];
        var headerEnd = -1;

        while (headerEnd < 0)
        {
            var read = await stream.ReadAsync(chunk.AsMemory(), ct);
            if (read == 0)
            {
                return (null, []);
            }

            buffer.Write(chunk, 0, read);
            headerEnd = FindHeaderEnd(buffer.GetBuffer(), (int)buffer.Length);
        }

        var all = buffer.ToArray();
        var headerText = Encoding.ASCII.GetString(all, 0, headerEnd);
        var requestLine = headerText.Split("\r\n", StringSplitOptions.None).FirstOrDefault() ?? string.Empty;

        var contentLength = 0;
        foreach (var line in headerText.Split("\r\n"))
        {
            if (line.StartsWith("Content-Length:", StringComparison.OrdinalIgnoreCase))
            {
                int.TryParse(line["Content-Length:".Length..].Trim(), out contentLength);
            }
        }

        var bodyStart = headerEnd + 4;
        var body = new byte[contentLength];
        var available = all.Length - bodyStart;
        var copied = Math.Min(Math.Max(0, available), contentLength);
        if (copied > 0)
        {
            Array.Copy(all, bodyStart, body, 0, copied);
        }

        while (copied < contentLength)
        {
            var read = await stream.ReadAsync(body.AsMemory(copied, contentLength - copied), ct);
            if (read == 0)
            {
                break;
            }

            copied += read;
        }

        return (requestLine, body);
    }

    private static int FindHeaderEnd(byte[] buffer, int length)
    {
        for (var i = 0; i + 3 < length; i++)
        {
            if (buffer[i] == 13 && buffer[i + 1] == 10 && buffer[i + 2] == 13 && buffer[i + 3] == 10)
            {
                return i;
            }
        }

        return -1;
    }

    private static string ParsePath(string requestLine)
    {
        var parts = requestLine.Split(' ');
        return parts.Length >= 2 ? parts[1] : "/";
    }

    private static async Task WriteResponseAsync(
        NetworkStream stream,
        int status,
        string content,
        CancellationToken ct,
        string contentType = "application/json; charset=utf-8")
    {
        var body = Encoding.UTF8.GetBytes(content);
        var reason = status == 200 ? "OK" : status == 404 ? "Not Found" : "Error";
        var header =
            $"HTTP/1.1 {status} {reason}\r\n" +
            $"Content-Type: {contentType}\r\n" +
            $"Content-Length: {body.Length}\r\n" +
            "Connection: close\r\n\r\n";

        await stream.WriteAsync(Encoding.ASCII.GetBytes(header), ct);
        await stream.WriteAsync(body, ct);
        await stream.FlushAsync(ct);
    }

    public void Dispose()
    {
        if (_disposed)
        {
            return;
        }

        _disposed = true;
        _cts.Cancel();
        try
        {
            _listener.Stop();
        }
        catch
        {
            // Уже остановлен.
        }

        try
        {
            _loop.Wait(TimeSpan.FromSeconds(1));
        }
        catch
        {
            // Не критично при завершении.
        }

        _cts.Dispose();
    }
}
