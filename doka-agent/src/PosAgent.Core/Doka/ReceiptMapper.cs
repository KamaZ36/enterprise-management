using PosAgent.Core.Upload;

namespace PosAgent.Core.Doka;

/// <summary>Преобразование разобранного чека DoKa в тело запроса серверу.</summary>
public static class ReceiptMapper
{
    public static PosReceipt ToApiModel(ParsedReceipt receipt) => new()
    {
        Guid = receipt.Guid,
        OccurredAt = receipt.OccurredAt,
        Kind = receipt.Kind,
        PaymentKind = receipt.PaymentKind,
        TotalKopecks = receipt.TotalKopecks,
        SubdivisionCode = receipt.SubdivisionCode,
        SubdivisionName = receipt.SubdivisionName,
        Cashier = receipt.Cashier,
        Shift = receipt.Shift,
        Number = receipt.Number,
        FdNumber = receipt.FdNumber,
        FpNumber = receipt.FpNumber,
        FnNumber = receipt.FnNumber,
        Warnings = [.. receipt.Warnings],
        Lines = receipt.Lines.Select(line => new PosReceiptLine
        {
            Guid = line.Guid,
            ProductGuid = line.ProductGuid,
            ProductName = line.ProductName,
            Unit = line.Unit,
            Quantity = DokaValueParser.FormatQuantity(line.Quantity),
            PriceKopecks = line.PriceKopecks,
            AmountKopecks = line.AmountKopecks,
            DiscountKopecks = line.DiscountKopecks,
            Barcode = line.Barcode,
            MarkCode = line.MarkCode,
        }).ToList(),
    };
}
