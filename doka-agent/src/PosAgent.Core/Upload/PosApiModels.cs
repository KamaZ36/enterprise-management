using System.Text.Json.Serialization;

namespace PosAgent.Core.Upload;

public sealed class PosBatchRequest
{
    public required PosSourceRef Source { get; init; }

    public required PosAgentInfo Agent { get; init; }

    public required PosFileInfo File { get; init; }

    public required List<PosReceipt> Receipts { get; init; }
}

public sealed class PosSourceRef
{
    public required string DokaOrgId { get; init; }
}

public sealed class PosAgentInfo
{
    public required string InstallId { get; init; }

    public required string Version { get; init; }

    public required string Hostname { get; init; }

    public DateTimeOffset ClockUtc { get; init; }
}

public sealed class PosFileInfo
{
    public required string Name { get; init; }

    public required string Sha256 { get; init; }

    public DateTimeOffset? ExportedAt { get; init; }
}

public sealed class PosReceipt
{
    public required string Guid { get; init; }

    public DateTimeOffset OccurredAt { get; init; }

    /// <summary>sale | return</summary>
    public required string Kind { get; init; }

    public required string PaymentKind { get; init; }

    public long TotalKopecks { get; init; }

    public string SubdivisionCode { get; init; } = string.Empty;

    public string SubdivisionName { get; init; } = string.Empty;

    public string Cashier { get; init; } = string.Empty;

    public string Shift { get; init; } = string.Empty;

    public string Number { get; init; } = string.Empty;

    public string FdNumber { get; init; } = string.Empty;

    public string FpNumber { get; init; } = string.Empty;

    public string FnNumber { get; init; } = string.Empty;

    public List<string> Warnings { get; init; } = [];

    public List<PosReceiptLine> Lines { get; init; } = [];
}

public sealed class PosReceiptLine
{
    public required string Guid { get; init; }

    public required string ProductGuid { get; init; }

    public string? ProductName { get; init; }

    public string Unit { get; init; } = string.Empty;

    /// <summary>Количество строкой без потери точности.</summary>
    public required string Quantity { get; init; }

    public long PriceKopecks { get; init; }

    public long AmountKopecks { get; init; }

    public long DiscountKopecks { get; init; }

    public string? Barcode { get; init; }

    public string? MarkCode { get; init; }
}

public sealed class PosBatchResponse
{
    public DateTimeOffset? ServerTime { get; init; }

    public string? BatchId { get; init; }

    public List<PosReceiptResult> Results { get; init; } = [];
}

public sealed class PosReceiptResult
{
    public string Guid { get; init; } = string.Empty;

    public string Status { get; init; } = string.Empty;

    public string? Message { get; init; }
}

public sealed class PosHeartbeatRequest
{
    public required string InstallId { get; init; }

    public required string Version { get; init; }

    public required string Hostname { get; init; }

    public required PosSourceRef Source { get; init; }

    public string Status { get; init; } = "ok";

    public int PendingReceipts { get; init; }

    public DateTimeOffset? LastSuccessAt { get; init; }

    public string? LastError { get; init; }

    public DateTimeOffset ClockUtc { get; init; }
}

public sealed class PosHeartbeatResponse
{
    public DateTimeOffset? ServerTime { get; init; }

    [JsonPropertyName("status")]
    public string? Status { get; init; }
}

public static class PosJson
{
    public static readonly System.Text.Json.JsonSerializerOptions Options = new()
    {
        PropertyNamingPolicy = System.Text.Json.JsonNamingPolicy.SnakeCaseLower,
        PropertyNameCaseInsensitive = true,
        DefaultIgnoreCondition = System.Text.Json.Serialization.JsonIgnoreCondition.WhenWritingNull,
        WriteIndented = false,
    };
}

public static class PosReceiptStatuses
{
    public const string Posted = "posted";
    public const string Duplicate = "duplicate";
    public const string PendingUnmapped = "pending_unmapped";
    public const string PendingStock = "pending_stock";
    public const string Rejected = "rejected";

    /// <summary>Любой 200 — доставка; дальше ответственность сервера.</summary>
    public static bool IsDelivered(string status) => status is
        Posted or Duplicate or PendingUnmapped or PendingStock;
}
