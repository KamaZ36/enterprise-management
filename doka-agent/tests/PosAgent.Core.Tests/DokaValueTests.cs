using FluentAssertions;
using PosAgent.Core.Doka;

namespace PosAgent.Core.Tests;

public sealed class DokaValueTests
{
    [Theory]
    [InlineData("27de7756-14ad-4d17-a482-b578611c605c915612757914", "27DE775614AD4D17A482B578611C605C915612757914")]
    [InlineData("2CF47D3B-A782-47F4-A3D3-B79BC005363C", "2CF47D3BA78247F4A3D3B79BC005363C")]
    [InlineData(" 1a537bd8-0c2e-4048-90cb-98625db13b3e ", "1A537BD80C2E404890CB98625DB13B3E")]
    [InlineData("", "")]
    public void Ids_are_canonicalized(string input, string expected)
    {
        DokaIds.Canonical(input).Should().Be(expected);
    }

    [Theory]
    [InlineData("322,8", 32280)]
    [InlineData("322.8", 32280)]
    [InlineData("250", 25000)]
    [InlineData("0", 0)]
    [InlineData("1 234,56", 123456)]
    [InlineData("", 0)]
    public void Money_is_converted_to_kopecks(string input, long expected)
    {
        DokaValueParser.ParseKopecks(input).Should().Be(expected);
    }

    [Fact]
    public void Money_rounds_away_from_zero()
    {
        DokaValueParser.ToKopecks(0.005m).Should().Be(1);
        DokaValueParser.ToKopecks(2.345m).Should().Be(235);
    }

    [Theory]
    [InlineData("0,512", "0.512")]
    [InlineData("1", "1")]
    [InlineData("2,50", "2.5")]
    public void Quantity_keeps_precision_without_trailing_zeros(string input, string expected)
    {
        DokaValueParser.FormatQuantity(DokaValueParser.ParseDecimal(input)).Should().Be(expected);
    }

    [Fact]
    public void Local_time_uses_supplied_zone_offset()
    {
        var zone = TimeZoneInfo.CreateCustomTimeZone("test+03", TimeSpan.FromHours(3), "test+03", "test+03");

        var value = DokaValueParser.ParseLocalDateTime("24.10.2026", "8:02:26", zone);

        value.ToString("yyyy-MM-ddTHH:mm:sszzz").Should().Be("2026-10-24T08:02:26+03:00");
    }

    [Fact]
    public void Bad_values_throw_format_exception()
    {
        var act = () => DokaValueParser.ParseKopecks("двадцать");
        act.Should().Throw<FormatException>();

        var act2 = () => DokaValueParser.ParseLocalDateTime("32.13.2026", "8:00:00", TimeZoneInfo.Utc);
        act2.Should().Throw<FormatException>();
    }
}
