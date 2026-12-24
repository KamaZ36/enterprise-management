using System.Net;
using System.Net.Http.Headers;
using System.Text;
using System.Text.Json;

namespace PosAgent.Core.Upload;

/// <summary>HTTP-клиент серверного модуля pos. Только исходящие запросы.</summary>
public sealed class PosApiClient : IDisposable
{
    private readonly HttpClient _http;
    private readonly bool _ownsHttpClient;

    public PosApiClient(HttpClient? httpClient = null)
    {
        _ownsHttpClient = httpClient is null;
        _http = httpClient ?? new HttpClient(new SocketsHttpHandler
        {
            ConnectTimeout = TimeSpan.FromSeconds(10),
            PooledConnectionLifetime = TimeSpan.FromMinutes(5),
            AutomaticDecompression = DecompressionMethods.All,
        })
        {
            Timeout = Timeout.InfiniteTimeSpan,
        };
    }

    public async Task<PosBatchResponse> SendBatchAsync(
        string baseUrl,
        string apiKey,
        string installId,
        PosBatchRequest request,
        int timeoutSeconds,
        CancellationToken ct = default)
    {
        var json = JsonSerializer.Serialize(request, PosJson.Options);

        string body;
        try
        {
            body = await PostAsync(ResolveUrl(baseUrl, "/api/pos/receipts"), apiKey, installId, json, timeoutSeconds, ct);
        }
        catch (PosApiConflictException)
        {
            // 409 — пакет уже был принят: считаем все чеки доставленными.
            return new PosBatchResponse
            {
                Results = request.Receipts
                    .Select(receipt => new PosReceiptResult
                    {
                        Guid = receipt.Guid,
                        Status = PosReceiptStatuses.Duplicate,
                    })
                    .ToList(),
            };
        }

        var response = JsonSerializer.Deserialize<PosBatchResponse>(body, PosJson.Options)
                       ?? throw new PosApiTransientException("Сервер вернул пустой ответ.");

        return response;
    }

    public async Task<PosHeartbeatResponse> SendHeartbeatAsync(
        string baseUrl,
        string apiKey,
        string installId,
        PosHeartbeatRequest request,
        int timeoutSeconds,
        CancellationToken ct = default)
    {
        var json = JsonSerializer.Serialize(request, PosJson.Options);
        var body = await PostAsync(ResolveUrl(baseUrl, "/api/pos/heartbeat"), apiKey, installId, json, timeoutSeconds, ct);

        return JsonSerializer.Deserialize<PosHeartbeatResponse>(body, PosJson.Options) ?? new PosHeartbeatResponse();
    }

    public static string ResolveUrl(string baseUrl, string path) =>
        baseUrl.TrimEnd('/') + path;

    private async Task<string> PostAsync(
        string url,
        string apiKey,
        string installId,
        string json,
        int timeoutSeconds,
        CancellationToken ct)
    {
        using var timeoutCts = CancellationTokenSource.CreateLinkedTokenSource(ct);
        timeoutCts.CancelAfter(TimeSpan.FromSeconds(Math.Clamp(timeoutSeconds, 5, 300)));

        using var request = new HttpRequestMessage(HttpMethod.Post, url)
        {
            Content = new StringContent(json, Encoding.UTF8, "application/json"),
        };
        request.Headers.Authorization = new AuthenticationHeaderValue("Bearer", apiKey);
        request.Headers.TryAddWithoutValidation("X-Agent-Version", AppInfo.Version);
        request.Headers.TryAddWithoutValidation("X-Install-Id", installId);
        request.Headers.Accept.Add(new MediaTypeWithQualityHeaderValue("application/json"));

        HttpResponseMessage response;
        try
        {
            response = await _http.SendAsync(request, HttpCompletionOption.ResponseContentRead, timeoutCts.Token);
        }
        catch (OperationCanceledException) when (!ct.IsCancellationRequested)
        {
            throw new PosApiTransientException($"Сервер не ответил за {timeoutSeconds} с.");
        }
        catch (HttpRequestException ex)
        {
            throw new PosApiTransientException($"Ошибка сети: {ex.Message}", null, ex);
        }

        using (response)
        {
            var body = await response.Content.ReadAsStringAsync(ct);
            var code = (int)response.StatusCode;

            if (response.IsSuccessStatusCode)
            {
                return body;
            }

            if (code is 400 or 422)
            {
                throw new PosApiRejectedException(
                    $"Сервер отверг данные ({code}): {Shorten(body)}",
                    code);
            }

            if (code is 401 or 403)
            {
                throw new PosApiAuthException(
                    code == 401
                        ? "Неверный или отозванный API-ключ (401)."
                        : "Ключ выдан другому источнику ИДорг (403).",
                    code);
            }

            if (code == 404)
            {
                throw new PosApiNotFoundException(
                    "Источник не зарегистрирован на сервере (404). Проверьте привязку кассы в админке.",
                    code);
            }

            if (code == 409)
            {
                throw new PosApiConflictException("Конфликт (409) — сервер уже принял этот пакет.", code);
            }

            if (code == 429)
            {
                var retryAfter = ParseRetryAfter(response);
                throw new PosApiTransientException(
                    "Сервер просит снизить частоту запросов (429).",
                    retryAfter);
            }

            if (code >= 500)
            {
                throw new PosApiTransientException($"Ошибка сервера ({code}): {Shorten(body)}");
            }

            throw new PosApiTransientException($"Неожиданный ответ сервера ({code}): {Shorten(body)}");
        }
    }

    private static TimeSpan? ParseRetryAfter(HttpResponseMessage response)
    {
        var retryAfter = response.Headers.RetryAfter;
        if (retryAfter?.Delta is { } delta)
        {
            return delta;
        }

        if (retryAfter?.Date is { } date)
        {
            var wait = date - DateTimeOffset.UtcNow;
            return wait > TimeSpan.Zero ? wait : TimeSpan.Zero;
        }

        return null;
    }

    private static string Shorten(string value) =>
        value.Length <= 400 ? value : value[..400] + "…";

    public void Dispose()
    {
        if (_ownsHttpClient)
        {
            _http.Dispose();
        }
    }
}
