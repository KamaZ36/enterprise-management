using System.Text.Json;
using System.Text.Json.Nodes;

var builder = WebApplication.CreateBuilder(args);
var app = builder.Build();

var expectedKey = Environment.GetEnvironmentVariable("MOCK_API_KEY") ?? "dev-key";
var state = new MockState();

app.MapGet("/", () => Results.Text(state.Describe(expectedKey), "text/plain; charset=utf-8"));

app.MapGet("/api/pos/last", () => Results.Text(state.LastPayload ?? "{}", "application/json"));

app.MapPost("/api/pos/receipts", async (HttpContext context) =>
{
    if (!TryAuthorize(context, expectedKey, out var installId, out var error))
    {
        return error!;
    }

    if (await ReadBody(context) is not { } body)
    {
        return Results.BadRequest(new { detail = "empty body" });
    }

    if (context.Request.Headers.TryGetValue("X-Mock-Status", out var forced) &&
        int.TryParse(forced.ToString(), out var statusCode))
    {
        return Results.StatusCode(statusCode);
    }

    try
    {
        using var document = JsonDocument.Parse(body);
        var root = document.RootElement;

        if (!root.TryGetProperty("receipts", out var receipts) || receipts.ValueKind != JsonValueKind.Array)
        {
            return Results.UnprocessableEntity(new { detail = "receipts[] is required" });
        }

        var results = new JsonArray();
        var count = 0;

        foreach (var receipt in receipts.EnumerateArray())
        {
            var guid = receipt.TryGetProperty("guid", out var guidElement) ? guidElement.GetString() : null;
            if (string.IsNullOrWhiteSpace(guid))
            {
                return Results.UnprocessableEntity(new { detail = "receipt.guid is required" });
            }

            count++;
            results.Add(new JsonObject
            {
                ["guid"] = guid,
                ["status"] = "posted",
                ["message"] = (string?)null,
            });
        }

        state.RecordBatch(body, count, installId);

        return Results.Json(new
        {
            server_time = DateTimeOffset.Now,
            batch_id = Guid.NewGuid().ToString(),
            results,
        });
    }
    catch (JsonException ex)
    {
        return Results.UnprocessableEntity(new { detail = ex.Message });
    }
});

app.MapPost("/api/pos/heartbeat", async (HttpContext context) =>
{
    if (!TryAuthorize(context, expectedKey, out var installId, out var error))
    {
        return error!;
    }

    if (await ReadBody(context) is not { } body)
    {
        return Results.BadRequest(new { detail = "empty body" });
    }

    state.RecordHeartbeat(installId);

    return Results.Json(new
    {
        server_time = DateTimeOffset.Now,
        status = "ok",
    });
});

app.Run();

static async Task<string?> ReadBody(HttpContext context)
{
    using var reader = new StreamReader(context.Request.Body);
    var body = await reader.ReadToEndAsync();
    return string.IsNullOrWhiteSpace(body) ? null : body;
}

static bool TryAuthorize(HttpContext context, string expectedKey, out string installId, out IResult? error)
{
    installId = context.Request.Headers["X-Install-Id"].ToString();
    error = null;

    var header = context.Request.Headers.Authorization.ToString();
    if (!header.StartsWith("Bearer ", StringComparison.OrdinalIgnoreCase) ||
        !string.Equals(header["Bearer ".Length..].Trim(), expectedKey, StringComparison.Ordinal))
    {
        error = Results.Json(new { detail = "invalid api key" }, statusCode: StatusCodes.Status401Unauthorized);
        return false;
    }

    if (string.IsNullOrWhiteSpace(installId))
    {
        error = Results.Json(new { detail = "X-Install-Id is required" }, statusCode: StatusCodes.Status400BadRequest);
        return false;
    }

    return true;
}

internal sealed class MockState
{
    private readonly object _sync = new();
    private int _batches;
    private int _receipts;
    private int _heartbeats;
    private DateTimeOffset? _lastBatchAt;
    private DateTimeOffset? _lastHeartbeatAt;
    private string? _lastInstallId;

    public string? LastPayload { get; private set; }

    public void RecordBatch(string payload, int receipts, string installId)
    {
        lock (_sync)
        {
            _batches++;
            _receipts += receipts;
            _lastBatchAt = DateTimeOffset.Now;
            _lastInstallId = installId;
            LastPayload = payload;
        }
    }

    public void RecordHeartbeat(string installId)
    {
        lock (_sync)
        {
            _heartbeats++;
            _lastHeartbeatAt = DateTimeOffset.Now;
            _lastInstallId = installId;
        }
    }

    public string Describe(string expectedKey)
    {
        lock (_sync)
        {
            return $"""
                PosAgent Mock Server
                ====================
                API-ключ:        {expectedKey}
                Пакетов:         {_batches}
                Чеков принято:   {_receipts}
                Heartbeat'ов:    {_heartbeats}
                Последний пакет: {_lastBatchAt:dd.MM.yyyy HH:mm:ss}
                Последний пульс: {_lastHeartbeatAt:dd.MM.yyyy HH:mm:ss}
                Установка:       {_lastInstallId ?? "—"}

                Эндпоинты:
                  POST /api/pos/receipts
                  POST /api/pos/heartbeat
                  GET  /api/pos/last

                Заголовок X-Mock-Status: 500/401/422 — принудительный ответ.
                """;
        }
    }
}
