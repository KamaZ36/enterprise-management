using System.Globalization;
using System.Text;
using System.Xml;
using System.Xml.Linq;

namespace PosAgent.Core.Doka;

public sealed class JournalParseException : Exception
{
    public JournalParseException(string message, Exception? inner = null) : base(message, inner)
    {
    }
}

/// <summary>
/// Потоковый разбор журнала продаж DoKa (cp1251, windows-1251 в XML-декларации).
/// Порядок блоков не важен: справочник и журнал сшиваются по GUIDтовар после чтения.
/// </summary>
public sealed class XmlJournalParser
{
    public const string SalesJournalDocumentType = "Журнал продаж";

    private readonly TimeZoneInfo _timeZone;

    static XmlJournalParser()
    {
        Encoding.RegisterProvider(CodePagesEncodingProvider.Instance);
    }

    public XmlJournalParser(TimeZoneInfo? timeZone = null)
    {
        _timeZone = timeZone ?? TimeZoneInfo.Local;
    }

    public ParsedJournal ParseFile(string path)
    {
        using var stream = new FileStream(
            path,
            FileMode.Open,
            FileAccess.Read,
            FileShare.ReadWrite | FileShare.Delete,
            bufferSize: 64 * 1024,
            FileOptions.SequentialScan);

        var journal = Parse(stream);
        return journal;
    }

    public ParsedJournal Parse(Stream stream)
    {
        var products = new Dictionary<string, DokaProduct>(StringComparer.Ordinal);
        var rawReceipts = new List<ParsedReceipt>();
        var duplicates = 0;
        DokaFileHeader? header = null;
        var warnings = new List<string>();

        try
        {
            using var textReader = new StreamReader(
                stream,
                Encoding.GetEncoding(1251),
                detectEncodingFromByteOrderMarks: true,
                bufferSize: 64 * 1024,
                leaveOpen: true);

            using var reader = XmlReader.Create(textReader, new XmlReaderSettings
            {
                IgnoreWhitespace = true,
                IgnoreComments = true,
                DtdProcessing = DtdProcessing.Ignore,
                CheckCharacters = false,
                CloseInput = false,
            });

            if (reader.ReadState == ReadState.Initial)
            {
                reader.Read();
            }

            while (!reader.EOF)
            {
                if (reader.NodeType != XmlNodeType.Element)
                {
                    reader.Read();
                    continue;
                }

                switch (reader.LocalName)
                {
                    case "Файл":
                        header = ReadHeader(reader);
                        reader.Read();
                        continue;

                    case "КарточкаТовара":
                    {
                        var element = ReadElement(reader);
                        var product = ParseProduct(element);
                        if (product.Guid.Length > 0)
                        {
                            products[product.Guid] = product;
                        }

                        continue;
                    }

                    case "СведЧек":
                    {
                        var element = ReadElement(reader);
                        var receipt = ParseReceipt(element);
                        if (receipt is not null)
                        {
                            rawReceipts.Add(receipt);
                        }

                        continue;
                    }

                    default:
                        reader.Read();
                        continue;
                }
            }
        }
        catch (XmlException ex)
        {
            throw new JournalParseException($"Файл не является корректным XML: {ex.Message}", ex);
        }
        catch (FormatException ex)
        {
            throw new JournalParseException(ex.Message, ex);
        }

        if (header is null)
        {
            throw new JournalParseException("В файле не найден корневой элемент <Файл>.");
        }

        if (header.FormVersion.Length > 0 &&
            int.TryParse(header.FormVersion, NumberStyles.Integer, CultureInfo.InvariantCulture, out var formVersion) &&
            formVersion > 1)
        {
            warnings.Add($"Неизвестная версия формы файла: {header.FormVersion}.");
        }

        if (!string.Equals(header.DocumentType, SalesJournalDocumentType, StringComparison.Ordinal))
        {
            warnings.Add($"Тип документа «{header.DocumentType}» не является журналом продаж.");
        }

        var receipts = new List<ParsedReceipt>(rawReceipts.Count);
        var seen = new HashSet<string>(StringComparer.Ordinal);

        foreach (var raw in rawReceipts)
        {
            var receipt = BuildReceipt(raw, products);
            if (!seen.Add(receipt.Guid))
            {
                duplicates++;
                continue;
            }

            receipts.Add(receipt);
        }

        var journal = new ParsedJournal
        {
            Header = header,
            ProductCount = products.Count,
            DuplicateReceiptCount = duplicates,
        };

        journal.Receipts.AddRange(receipts);
        journal.Warnings.AddRange(warnings);
        return journal;
    }

    private static DokaFileHeader ReadHeader(XmlReader reader)
    {
        var dateText = reader.GetAttribute("ДатаДок");
        var timeText = reader.GetAttribute("ВремяДок");
        DateTimeOffset? exportedAt = null;
        try
        {
            if (!string.IsNullOrWhiteSpace(dateText))
            {
                exportedAt = DokaValueParser.ParseLocalDateTime(dateText, timeText, TimeZoneInfo.Local);
            }
        }
        catch (FormatException)
        {
            exportedAt = null;
        }

        return new DokaFileHeader
        {
            FileName = reader.GetAttribute("НаимФайл") ?? string.Empty,
            FormVersion = reader.GetAttribute("ВерсФорм") ?? string.Empty,
            ProgramVersion = reader.GetAttribute("ВерсПрог") ?? string.Empty,
            DocumentType = reader.GetAttribute("ТипДок") ?? string.Empty,
            ExportedAt = exportedAt,
            OrganizationName = reader.GetAttribute("НаимОрг") ?? string.Empty,
            Inn = reader.GetAttribute("ИНН") ?? string.Empty,
            DokaOrgId = reader.GetAttribute("ИД") ?? string.Empty,
        };
    }

    /// <summary>Читает элемент целиком через subtree и сдвигает основной reader за его конец.</summary>
    private static XElement ReadElement(XmlReader reader)
    {
        XElement element;
        using (var subtree = reader.ReadSubtree())
        {
            element = XElement.Load(subtree, LoadOptions.None);
        }

        reader.Read();
        return element;
    }

    private static DokaProduct ParseProduct(XElement element)
    {
        var name = Text(element, "Наименование");
        if (string.IsNullOrWhiteSpace(name))
        {
            name = Text(element, "КраткНаимТов");
        }

        var barcode = Text(element, "ШтрихКод");

        return new DokaProduct
        {
            Guid = DokaIds.Canonical(Text(element, "GUIDтовар")),
            Code = Text(element, "КодНом"),
            Name = name.Trim(),
            Unit = Text(element, "Ед").Trim(),
            Group = Text(element, "Группа").Trim(),
            Barcode = string.IsNullOrWhiteSpace(barcode) ? null : barcode.Trim(),
            Archived = Text(element, "Архив") == "1",
        };
    }

    private ParsedReceipt? ParseReceipt(XElement element)
    {
        var guid = DokaIds.Canonical(Text(element, "GUIDКасса"));
        if (guid.Length == 0)
        {
            throw new JournalParseException("В чеке отсутствует GUIDКасса.");
        }

        var typeCode = Text(element, "ТипЧек").Trim();
        var kind = typeCode switch
        {
            "-1" => "return",
            _ => "sale",
        };

        var warnings = new List<string>();
        if (typeCode is not ("1" or "-1"))
        {
            warnings.Add($"Неизвестный ТипЧек «{typeCode}», чек считается продажей.");
        }

        DateTimeOffset occurredAt;
        try
        {
            occurredAt = DokaValueParser.ParseLocalDateTime(
                Text(element, "Дата"),
                Text(element, "Время"),
                _timeZone);
        }
        catch (FormatException ex)
        {
            throw new JournalParseException($"Чек {guid}: {ex.Message}", ex);
        }

        var total = DokaValueParser.ParseKopecks(Text(element, "СумОпл"));
        var receipt = new ParsedReceipt
        {
            Guid = guid,
            OccurredAt = occurredAt,
            Kind = kind,
            PaymentKind = MapPayment(Text(element, "ВидОплаты")),
            TotalKopecks = total,
            SubdivisionCode = Text(element, "Подразделение").Trim(),
            SubdivisionName = Text(element, "НаимПодр").Trim(),
            Cashier = Text(element, "Кассир").Trim(),
            Shift = Text(element, "Смена").Trim(),
            Number = Text(element, "НомЧек").Trim(),
            FdNumber = Text(element, "НомФД").Trim(),
            FpNumber = Text(element, "НомФП").Trim(),
            FnNumber = Text(element, "НомерФН").Trim(),
        };

        receipt.Warnings.AddRange(warnings);

        var composition = element.Element("СведЧекСостав");
        if (composition is not null)
        {
            foreach (var lineElement in composition.Elements("Строка"))
            {
                var line = ParseLine(lineElement);
                if (line is not null)
                {
                    receipt.Lines.Add(line);
                }
            }
        }

        return receipt;
    }

    private static ParsedReceiptLine? ParseLine(XElement element)
    {
        var guid = DokaIds.Canonical(Text(element, "GUIDСтроки"));
        var productGuid = DokaIds.Canonical(Text(element, "Товар"));
        if (guid.Length == 0 || productGuid.Length == 0)
        {
            return null;
        }

        var discount = Text(element, "Скидка");
        var mark = Text(element, "Марка");
        var barcode = Text(element, "ШК");

        return new ParsedReceiptLine
        {
            Guid = guid,
            ProductGuid = productGuid,
            Quantity = DokaValueParser.ParseDecimal(Text(element, "КолВо")),
            PriceKopecks = DokaValueParser.ParseKopecks(Text(element, "Цена")),
            AmountKopecks = DokaValueParser.ParseKopecks(Text(element, "Сумма")),
            DiscountKopecks = DokaValueParser.ParseKopecks(discount),
            Barcode = string.IsNullOrWhiteSpace(barcode) ? null : barcode.Trim(),
            MarkCode = string.IsNullOrWhiteSpace(mark) ? null : mark.Trim(),
        };
    }

    private static ParsedReceipt BuildReceipt(ParsedReceipt receipt, Dictionary<string, DokaProduct> products)
    {
        var unknownProducts = new HashSet<string>(StringComparer.Ordinal);
        var hasNonPositiveQuantity = false;

        foreach (var line in receipt.Lines)
        {
            if (products.TryGetValue(line.ProductGuid, out var product))
            {
                line.ProductName = product.Name;
                line.Unit = product.Unit;
                if (line.Barcode is null && product.Barcode is not null)
                {
                    line.Barcode = product.Barcode;
                }
            }
            else
            {
                unknownProducts.Add(line.ProductGuid);
            }

            if (line.Quantity <= 0 && receipt.Kind == "sale")
            {
                hasNonPositiveQuantity = true;
            }
        }

        foreach (var unknown in unknownProducts)
        {
            receipt.Warnings.Add($"Товар {unknown} отсутствует в справочнике файла.");
        }

        if (hasNonPositiveQuantity)
        {
            receipt.Warnings.Add("В чеке есть строка с нулевым или отрицательным количеством.");
        }

        if (Math.Abs(receipt.LinesTotalKopecks - receipt.TotalKopecks) > 1)
        {
            receipt.Warnings.Add(
                $"Сумма строк ({receipt.LinesTotalKopecks / 100m:0.00}) не совпадает с СумОпл ({receipt.TotalKopecks / 100m:0.00}).");
        }

        return receipt;
    }

    private static string MapPayment(string code) => code.Trim() switch
    {
        "1" => "cash",
        "2" => "card",
        "" => "unknown",
        var other => $"unknown:{other}",
    };

    private static string Text(XElement parent, string name) => parent.Element(name)?.Value ?? string.Empty;
}
