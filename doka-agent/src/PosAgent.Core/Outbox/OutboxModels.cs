namespace PosAgent.Core.Outbox;

public static class FileStatus
{
    public const string New = "new";
    public const string Parsed = "parsed";
    public const string Skipped = "skipped";
    public const string Error = "error";
}

public static class ReceiptStatus
{
    public const string Pending = "pending";
    public const string Sent = "sent";
    public const string Rejected = "rejected";
}

public sealed class OutboxFile
{
    public long Id { get; set; }

    public required string Path { get; init; }

    public required string Name { get; init; }

    public required string Sha256 { get; init; }

    public long SizeBytes { get; init; }

    public DateTimeOffset? ExportedAt { get; init; }

    public DateTimeOffset FirstSeenAt { get; init; } = DateTimeOffset.Now;

    public DateTimeOffset? ProcessedAt { get; init; }

    public string Status { get; init; } = FileStatus.New;

    public string? Error { get; init; }

    public string? DokaOrgId { get; init; }

    public string? OrganizationName { get; init; }

    public string? FnNumber { get; init; }

    public int ReceiptsCount { get; init; }

    public int LinesCount { get; init; }

    public long TotalKopecks { get; init; }

    public int NewReceipts { get; init; }
}

public sealed class OutboxReceipt
{
    public required string Guid { get; init; }

    public DateTimeOffset OccurredAt { get; init; }

    public required string Kind { get; init; }

    public long TotalKopecks { get; init; }

    public required string PayloadJson { get; init; }
}

public sealed class PendingReceipt
{
    public required string Guid { get; init; }

    public long FileId { get; init; }

    public required string PayloadJson { get; init; }

    public int Attempts { get; init; }

    public required string FileName { get; init; }

    public string Sha256 { get; init; } = string.Empty;

    public DateTimeOffset? ExportedAt { get; init; }

    public string? DokaOrgId { get; init; }

    public string? OrganizationName { get; init; }
}

public sealed class OutboxStats
{
    public int PendingCount { get; init; }

    public int RejectedCount { get; init; }

    public int SentToday { get; init; }

    public int FilesToday { get; init; }

    public DateTimeOffset? LastSuccessAt { get; init; }

    public string? LastError { get; init; }
}

public sealed class FileListItem
{
    public long Id { get; init; }

    public string Name { get; init; } = string.Empty;

    public string Path { get; init; } = string.Empty;

    public string Sha256 { get; init; } = string.Empty;

    public long SizeBytes { get; init; }

    public DateTimeOffset? ExportedAt { get; init; }

    public DateTimeOffset FirstSeenAt { get; init; }

    public string Status { get; init; } = string.Empty;

    public string? Error { get; init; }

    public int ReceiptsCount { get; init; }

    public int LinesCount { get; init; }

    public long TotalKopecks { get; init; }

    public int NewReceipts { get; init; }
}

public sealed class ReceiptRow
{
    public string Guid { get; init; } = string.Empty;

    public long FileId { get; init; }

    public DateTimeOffset OccurredAt { get; init; }

    public string Kind { get; init; } = string.Empty;

    public long TotalKopecks { get; init; }

    public string Status { get; init; } = string.Empty;

    public string? ServerStatus { get; init; }

    public int Attempts { get; init; }

    public string? LastError { get; init; }

    public DateTimeOffset? SentAt { get; init; }
}

public sealed class DbState
{
    public required string Path { get; init; }

    public long SizeBytes { get; init; }

    public int UserVersion { get; init; }

    public int FilesCount { get; init; }

    public int ReceiptsCount { get; init; }

    public int PendingCount { get; init; }

    public string? LatestOrgName { get; init; }

    public string? LatestDokaOrgId { get; init; }

    public string? LatestFnNumber { get; init; }
}
