namespace PosAgent.Core.Doka;

public sealed class DokaProduct
{
    public required string Guid { get; init; }

    public string Code { get; init; } = string.Empty;

    public string Name { get; init; } = string.Empty;

    public string Unit { get; init; } = string.Empty;

    public string Group { get; init; } = string.Empty;

    public string? Barcode { get; set; }

    public bool Archived { get; init; }
}

public sealed class ParsedReceiptLine
{
    public required string Guid { get; init; }

    public required string ProductGuid { get; init; }

    public string? ProductName { get; set; }

    public string Unit { get; set; } = string.Empty;

    public decimal Quantity { get; init; }

    public long PriceKopecks { get; init; }

    public long AmountKopecks { get; init; }

    public long DiscountKopecks { get; init; }

    public string? Barcode { get; set; }

    public string? MarkCode { get; init; }
}

public sealed class ParsedReceipt
{
    public required string Guid { get; init; }

    public DateTimeOffset OccurredAt { get; init; }

    /// <summary>sale | return</summary>
    public required string Kind { get; init; }

    /// <summary>cash | card | unknown[:код]</summary>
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

    public List<string> Warnings { get; } = [];

    public List<ParsedReceiptLine> Lines { get; } = [];

    public long LinesTotalKopecks => Lines.Sum(line => line.AmountKopecks);
}

public sealed class DokaFileHeader
{
    public string FileName { get; init; } = string.Empty;

    public string FormVersion { get; init; } = string.Empty;

    public string ProgramVersion { get; init; } = string.Empty;

    public string DocumentType { get; init; } = string.Empty;

    public DateTimeOffset? ExportedAt { get; init; }

    public string OrganizationName { get; init; } = string.Empty;

    public string Inn { get; init; } = string.Empty;

    /// <summary>ИДорг — ключ источника.</summary>
    public string DokaOrgId { get; init; } = string.Empty;
}

public sealed class ParsedJournal
{
    public required DokaFileHeader Header { get; init; }

    public List<ParsedReceipt> Receipts { get; } = [];

    public List<string> Warnings { get; } = [];

    public int ProductCount { get; init; }

    public int LineCount => Receipts.Sum(receipt => receipt.Lines.Count);

    public long TotalKopecks => Receipts.Sum(receipt => receipt.TotalKopecks);

    public int DuplicateReceiptCount { get; init; }
}
