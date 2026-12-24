using FluentAssertions;
using PosAgent.Core.Infrastructure;
using PosAgent.Core.Settings;

namespace PosAgent.Core.Tests;

public sealed class SettingsTests : IDisposable
{
    private readonly string _dir;

    public SettingsTests()
    {
        _dir = Path.Combine(Path.GetTempPath(), "posagent-tests", "settings-" + Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(_dir);
    }

    [Fact]
    public void Missing_config_returns_defaults_with_install_id()
    {
        var store = new SettingsStore(new AppPaths(_dir));

        var settings = store.Load(out var warning);

        warning.Should().BeNull();
        settings.InstallId.Should().NotBeNullOrWhiteSpace();
        Guid.TryParse(settings.InstallId, out _).Should().BeTrue();
        settings.Source.FilePattern.Should().Be("Обмен_Продаж_*.xml");
        settings.Schedule.DailyAt.Should().Be("18:05");
    }

    [Fact]
    public void Broken_config_is_backed_up_and_replaced()
    {
        var paths = new AppPaths(_dir);
        File.WriteAllText(paths.ConfigFile, "{ broken json");

        var settings = new SettingsStore(paths).Load(out var warning);

        warning.Should().Contain("повреждён");
        settings.InstallId.Should().NotBeNullOrWhiteSpace();
        Directory.GetFiles(_dir, "config.bad-*.json").Should().ContainSingle();
        File.Exists(paths.ConfigFile).Should().BeFalse();
    }

    [Fact]
    public void Settings_round_trip_through_disk()
    {
        var store = new SettingsStore(new AppPaths(_dir));
        var settings = store.Load(out _);
        settings.Connection.BaseUrl = "https://erp.example.ru";
        settings.SetApiKey("super-secret");
        settings.Source.Folder = _dir;
        settings.Schedule.DailyAt = "19:15";

        store.Save(settings);
        var loaded = store.Load(out _);

        loaded.Connection.BaseUrl.Should().Be("https://erp.example.ru");
        loaded.GetApiKey().Should().Be("super-secret");
        loaded.Connection.ApiKeyProtected.Should().NotContain("super-secret");
        loaded.Schedule.DailyAt.Should().Be("19:15");
        loaded.InstallId.Should().Be(settings.InstallId);
    }

    [Fact]
    public void Api_key_is_hidden_from_plain_config_file()
    {
        var paths = new AppPaths(_dir);
        var store = new SettingsStore(paths);
        var settings = store.Load(out _);
        settings.SetApiKey("key-123456");
        store.Save(settings);

        var raw = File.ReadAllText(paths.ConfigFile);
        raw.Should().NotContain("key-123456");
        raw.Should().Contain("apiKeyProtected");
    }

    [Fact]
    public void Validator_reports_missing_values()
    {
        var settings = new AppSettings
        {
            Connection = new ConnectionSettings { BaseUrl = "", ApiKeyProtected = "" },
            Source = new SourceSettings { Folder = Path.Combine(_dir, "nope"), FilePattern = "" },
        };

        var errors = SettingsValidator.Validate(settings);

        errors.Should().Contain(error => error.Contains("Адрес сервера"));
        errors.Should().Contain(error => error.Contains("API-ключ"));
        errors.Should().Contain(error => error.Contains("Папка DoKa"));
        errors.Should().Contain(error => error.Contains("Маска файлов"));
    }

    [Fact]
    public void Validator_requires_https_except_localhost()
    {
        var settings = new AppSettings();
        settings.Connection.BaseUrl = "http://erp.example.ru";
        settings.SetApiKey("key");
        settings.Source.Folder = _dir;

        SettingsValidator.Validate(settings).Should().Contain(e => e.Contains("https"));

        settings.Connection.BaseUrl = "http://localhost:8080";
        SettingsValidator.Validate(settings).Should().BeEmpty();
    }

    [Fact]
    public void Validator_accepts_complete_settings()
    {
        var settings = new AppSettings();
        settings.Connection.BaseUrl = "https://erp.example.ru";
        settings.SetApiKey("key");
        settings.Source.Folder = _dir;
        settings.Source.ExpectedDokaOrgId = "915612757914";

        SettingsValidator.Validate(settings).Should().BeEmpty();
        SettingsValidator.IsReady(settings).Should().BeTrue();
    }

    [Fact]
    public void Import_from_round_trips_and_validates()
    {
        var store = new SettingsStore(new AppPaths(_dir));
        var settings = store.Load(out _);
        settings.Source.ImportFrom = "2026-10-29T21:40:00";
        store.Save(settings);

        var loaded = store.Load(out _);
        loaded.Source.ImportFrom.Should().Be("2026-10-29T21:40:00");

        var valid = new AppSettings();
        valid.Connection.BaseUrl = "https://erp.example.ru";
        valid.SetApiKey("key");
        valid.Source.Folder = _dir;
        valid.Source.ImportFrom = "2026-10-29T21:40:00";
        SettingsValidator.Validate(valid).Should().BeEmpty();

        valid.Source.ImportFrom = "не дата";
        SettingsValidator.Validate(valid).Should().Contain(e => e.Contains("Начало импорта"));
    }

    [Theory]
    [InlineData("18:05", true)]
    [InlineData("8:05", true)]
    [InlineData("23:30", true)]
    [InlineData("25:00", false)]
    [InlineData("вечером", false)]
    public void Time_parser_works(string value, bool expected)
    {
        SettingsValidator.TryParseTime(value, out _).Should().Be(expected);
    }

    public void Dispose()
    {
        try
        {
            Directory.Delete(_dir, recursive: true);
        }
        catch
        {
            // Не критично.
        }
    }
}
