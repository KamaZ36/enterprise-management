using FluentAssertions;
using PosAgent.Core.Doka;

namespace PosAgent.Core.Tests;

public sealed class XmlJournalParserTests
{
    private static readonly TimeZoneInfo TestZone =
        TimeZoneInfo.CreateCustomTimeZone("test+03", TimeSpan.FromHours(3), "test+03", "test+03");

    private static string Sample(string name) =>
        Path.Combine(AppContext.BaseDirectory, "samples", name);

    [Theory]
    [InlineData("cafe_2026-10-27.xml", 209, 637, 94, "915612757914", "ИП Струк Е. Н.")]
    [InlineData("cafe_2026-10-24.xml", 229, 692, 92, "915612757914", "ИП Струк Е. Н.")]
    [InlineData("shop_2026-10-27.xml", 137, 290, 69, "964896450583", "Струк Е. Н.")]
    [InlineData("shop_2026-10-24.xml", 127, 259, 65, "964896450583", "Струк Е. Н.")]
    public void Parses_real_files_with_expected_counts(
        string file,
        int receipts,
        int lines,
        int products,
        string orgId,
        string organization)
    {
        var journal = new XmlJournalParser(TestZone).ParseFile(Sample(file));

        journal.Receipts.Should().HaveCount(receipts);
        journal.LineCount.Should().Be(lines);
        journal.ProductCount.Should().Be(products);
        journal.Header.DocumentType.Should().Be("Журнал продаж");
        journal.Header.DokaOrgId.Should().Be(orgId);
        journal.Header.OrganizationName.Should().Be(organization);
        journal.Header.Inn.Should().Be("360900586761");
        journal.Header.FormVersion.Should().Be("1");
        journal.DuplicateReceiptCount.Should().Be(0);
    }

    [Theory]
    [InlineData("cafe_2026-10-27.xml", 9863905)]
    [InlineData("cafe_2026-10-24.xml", 9916895)]
    [InlineData("shop_2026-10-27.xml", 11649818)]
    [InlineData("shop_2026-10-24.xml", 10226040)]
    public void Total_is_sum_of_receipts(string file, long expectedKopecks)
    {
        var journal = new XmlJournalParser(TestZone).ParseFile(Sample(file));

        journal.TotalKopecks.Should().Be(expectedKopecks);
        journal.Receipts.Sum(r => r.LinesTotalKopecks).Should().Be(expectedKopecks);
    }

    [Fact]
    public void Receipt_guids_are_canonical_and_unique()
    {
        var journal = new XmlJournalParser(TestZone).ParseFile(Sample("cafe_2026-10-27.xml"));

        journal.Receipts.Select(r => r.Guid).Should().OnlyHaveUniqueItems();
        journal.Receipts.Should().OnlyContain(r => r.Guid.Length == 44);
        journal.Receipts.Should().OnlyContain(r => r.Guid.All(c => char.IsAsciiHexDigitUpper(c)));

        var first = journal.Receipts[0];
        first.OccurredAt.Should().Be(new DateTimeOffset(2026, 10, 24, 8, 2, 26, TimeSpan.FromHours(3)));
        first.Kind.Should().Be("sale");
        first.TotalKopecks.Should().Be(25000);
    }

    [Fact]
    public void Lines_have_product_names_and_units_from_dictionary()
    {
        var journal = new XmlJournalParser(TestZone).ParseFile(Sample("cafe_2026-10-27.xml"));
        var line = journal.Receipts
            .SelectMany(r => r.Lines)
            .First(item => item.ProductGuid == "1A537BD80C2E404890CB98625DB13B3E");

        line.ProductName.Should().Be("Комплексный обед");
        line.Unit.Should().Be("шт");

        journal.Receipts.SelectMany(r => r.Lines).Should().OnlyContain(item => !string.IsNullOrWhiteSpace(item.ProductName));
    }

    [Fact]
    public void Payment_kinds_are_mapped()
    {
        var journal = new XmlJournalParser(TestZone).ParseFile(Sample("cafe_2026-10-27.xml"));

        journal.Receipts.Should().Contain(r => r.PaymentKind == "cash");
        journal.Receipts.Should().Contain(r => r.PaymentKind == "card");
        journal.Receipts.Should().OnlyContain(r => r.PaymentKind == "cash" || r.PaymentKind == "card");
    }

    [Fact]
    public void Footer_warnings_are_absent_for_clean_files()
    {
        var journal = new XmlJournalParser(TestZone).ParseFile(Sample("shop_2026-10-27.xml"));

        journal.Warnings.Should().BeEmpty();
        journal.Receipts.SelectMany(r => r.Warnings).Should().BeEmpty();
    }
}
