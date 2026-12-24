using System.Net;
using System.Text;
using System.Text.Json;
using FluentAssertions;
using PosAgent.Core.Upload;

namespace PosAgent.Core.Tests;

public sealed class PosApiClientTests
{
    private sealed class StubHandler : HttpMessageHandler
    {
        private readonly Func<HttpRequestMessage, string, HttpResponseMessage> _responder;

        public StubHandler(Func<HttpRequestMessage, string, HttpResponseMessage> responder)
        {
            _responder = responder;
        }

        public string? LastBody { get; private set; }

        public HttpRequestMessage? LastRequest { get; private set; }

        protected override async Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken cancellationToken)
        {
            LastRequest = request;
            LastBody = request.Content is null ? null : await request.Content.ReadAsStringAsync(cancellationToken);
            return _responder(request, LastBody ?? string.Empty);
        }
    }

    private static PosBatchRequest CreateRequest() => new()
    {
        Source = new PosSourceRef { DokaOrgId = "915612757914" },
        Agent = new PosAgentInfo
        {
            InstallId = "install-1",
            Version = "1.0.0",
            Hostname = "PC-TEST",
            ClockUtc = DateTimeOffset.UtcNow,
        },
        File = new PosFileInfo
        {
            Name = "Обмен_Продаж_1.xml",
            Sha256 = "abc",
            ExportedAt = new DateTimeOffset(2026, 10, 27, 17, 56, 45, TimeSpan.FromHours(3)),
        },
        Receipts =
        [
            new PosReceipt
            {
                Guid = "27DE775614AD4D17A482B578611C605C915612757914",
                OccurredAt = new DateTimeOffset(2026, 10, 24, 8, 2, 26, TimeSpan.FromHours(3)),
                Kind = "sale",
                PaymentKind = "card",
                TotalKopecks = 25000,
                Lines =
                [
                    new PosReceiptLine
                    {
                        Guid = "A0F13AA47AF4468F8CD2EF7CF14E3674",
                        ProductGuid = "1A537BD80C2E404890CB98625DB13B3E",
                        ProductName = "Медовик",
                        Unit = "кг",
                        Quantity = "0.512",
                        PriceKopecks = 25000,
                        AmountKopecks = 25000,
                    },
                ],
            },
        ],
    };

    [Fact]
    public async Task Successful_batch_is_parsed_and_request_is_snake_case()
    {
        var handler = new StubHandler((_, _) => new HttpResponseMessage(HttpStatusCode.OK)
        {
            Content = new StringContent(
                """{"server_time":"2026-10-27T18:05:03+03:00","batch_id":"0199","results":[{"guid":"27DE775614AD4D17A482B578611C605C915612757914","status":"posted"}]}""",
                Encoding.UTF8,
                "application/json"),
        });
        using var client = new PosApiClient(new HttpClient(handler));

        var response = await client.SendBatchAsync(
            "https://erp.example.ru",
            "secret-key",
            "install-1",
            CreateRequest(),
            30);

        response.Results.Should().ContainSingle().Which.Status.Should().Be("posted");
        response.ServerTime.Should().Be(new DateTimeOffset(2026, 10, 27, 18, 5, 3, TimeSpan.FromHours(3)));

        handler.LastRequest!.RequestUri!.ToString().Should().Be("https://erp.example.ru/api/pos/receipts");
        handler.LastRequest.Headers.Authorization!.Parameter.Should().Be("secret-key");
        handler.LastRequest.Headers.GetValues("X-Install-Id").Should().ContainSingle().Which.Should().Be("install-1");

        using var json = JsonDocument.Parse(handler.LastBody!);
        var root = json.RootElement;
        root.GetProperty("source").GetProperty("doka_org_id").GetString().Should().Be("915612757914");
        root.GetProperty("agent").GetProperty("install_id").GetString().Should().Be("install-1");
        root.GetProperty("file").GetProperty("exported_at").GetString().Should().Be("2026-10-27T17:56:45+03:00");

        var receipt = root.GetProperty("receipts")[0];
        receipt.GetProperty("occurred_at").GetString().Should().Be("2026-10-24T08:02:26+03:00");
        receipt.GetProperty("total_kopecks").GetInt64().Should().Be(25000);
        receipt.GetProperty("lines")[0].GetProperty("quantity").GetString().Should().Be("0.512");
    }

    [Fact]
    public async Task Unauthorized_raises_auth_exception()
    {
        var handler = new StubHandler((_, _) => new HttpResponseMessage(HttpStatusCode.Unauthorized));
        using var client = new PosApiClient(new HttpClient(handler));

        var act = () => client.SendBatchAsync("https://erp.example.ru", "bad", "i", CreateRequest(), 30);

        await act.Should().ThrowAsync<PosApiAuthException>()
            .WithMessage("*ключ*");
    }

    [Fact]
    public async Task Conflict_is_treated_as_duplicate()
    {
        var handler = new StubHandler((_, _) => new HttpResponseMessage(HttpStatusCode.Conflict));
        using var client = new PosApiClient(new HttpClient(handler));

        var response = await client.SendBatchAsync("https://erp.example.ru", "key", "i", CreateRequest(), 30);

        response.Results.Should().ContainSingle().Which.Status.Should().Be(PosReceiptStatuses.Duplicate);
    }

    [Fact]
    public async Task Server_error_is_transient()
    {
        var handler = new StubHandler((_, _) => new HttpResponseMessage(HttpStatusCode.BadGateway));
        using var client = new PosApiClient(new HttpClient(handler));

        var act = () => client.SendBatchAsync("https://erp.example.ru", "key", "i", CreateRequest(), 30);

        await act.Should().ThrowAsync<PosApiTransientException>();
    }

    [Fact]
    public async Task Validation_error_is_not_retried()
    {
        var handler = new StubHandler((_, _) => new HttpResponseMessage(HttpStatusCode.UnprocessableEntity)
        {
            Content = new StringContent("""{"detail":"bad guid"}""", Encoding.UTF8, "application/json"),
        });
        using var client = new PosApiClient(new HttpClient(handler));

        var act = () => client.SendBatchAsync("https://erp.example.ru", "key", "i", CreateRequest(), 30);

        await act.Should().ThrowAsync<PosApiRejectedException>().WithMessage("*bad guid*");
    }

    [Fact]
    public async Task Rate_limit_honours_retry_after()
    {
        var handler = new StubHandler((_, _) =>
        {
            var response = new HttpResponseMessage((HttpStatusCode)429);
            response.Headers.RetryAfter = new System.Net.Http.Headers.RetryConditionHeaderValue(TimeSpan.FromSeconds(42));
            return response;
        });
        using var client = new PosApiClient(new HttpClient(handler));

        var act = () => client.SendBatchAsync("https://erp.example.ru", "key", "i", CreateRequest(), 30);

        var exception = await act.Should().ThrowAsync<PosApiTransientException>();
        exception.Which.RetryAfter.Should().Be(TimeSpan.FromSeconds(42));
    }
}

public sealed class BackoffPolicyTests
{
    [Fact]
    public void Delays_grow_and_are_capped()
    {
        var first = PosAgent.Core.Scheduling.BackoffPolicy.GetDelay(0);
        var last = PosAgent.Core.Scheduling.BackoffPolicy.GetDelay(6);

        first.Should().BeGreaterThan(TimeSpan.FromSeconds(20));
        first.Should().BeLessThan(TimeSpan.FromSeconds(40));
        last.Should().BeLessThanOrEqualTo(PosAgent.Core.Scheduling.BackoffPolicy.MaxDelay);
        last.Should().BeGreaterThan(TimeSpan.FromMinutes(10));
    }

    [Fact]
    public void Retry_after_wins_but_is_capped()
    {
        PosAgent.Core.Scheduling.BackoffPolicy.GetDelay(0, TimeSpan.FromSeconds(90))
            .Should().Be(TimeSpan.FromSeconds(90));

        PosAgent.Core.Scheduling.BackoffPolicy.GetDelay(0, TimeSpan.FromHours(2))
            .Should().Be(PosAgent.Core.Scheduling.BackoffPolicy.MaxDelay);
    }
}
