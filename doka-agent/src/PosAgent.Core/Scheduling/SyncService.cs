using System.Collections.Concurrent;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using PosAgent.Core.Doka;
using PosAgent.Core.Infrastructure;
using PosAgent.Core.Logging;
using PosAgent.Core.Outbox;
using PosAgent.Core.Settings;
using PosAgent.Core.Upload;
using Serilog;

namespace PosAgent.Core.Scheduling;

/// <summary>
/// Фоновый сборщик: следит за папкой DoKa, разбирает журналы, складывает чеки в SQLite
/// и отправляет их на сервер. Работает без UI, все события — через лог и StateChanged.
/// </summary>
public sealed class SyncService : IAsyncDisposable
{
    private const int MaxFilesPerCycle = 200;
    private const int MaxBatchesPerCycle = 20;
    private const long MaxBatchBytes = 5 * 1024 * 1024;
    private static readonly TimeSpan StableFileAge = TimeSpan.FromSeconds(5);
    private static readonly TimeSpan FileCacheTtl = TimeSpan.FromHours(1);

    private readonly AppPaths _paths;
    private readonly OutboxStore _outbox;
    private readonly PosApiClient _api;
    private readonly ILogger _log;
    private readonly XmlJournalParser _parser = new();
    private readonly SemaphoreSlim _gate = new(1, 1);
    private readonly ConcurrentDictionary<string, FileFingerprint> _fileCache = new(StringComparer.OrdinalIgnoreCase);
    private readonly object _stateLock = new();

    private volatile AppSettings _settings;
    private CancellationTokenSource? _loopCts;
    private Task? _loopTask;

    private bool _paused;
    private bool _running;
    private bool _configured;
    private string? _fatalKind;
    private DateTimeOffset? _lastRunAt;
    private DateTimeOffset? _lastSuccessAt;
    private DateTimeOffset? _lastHeartbeatAt;
    private string? _lastError;
    private string? _lastErrorDetail;
    private string? _connectionError;
    private string? _clockDrift;
    private int _lastKnownPending;

    public SyncService(
        AppPaths paths,
        SettingsStore settingsStore,
        OutboxStore outbox,
        PosApiClient api,
        ILogger log)
    {
        _paths = paths;
        _outbox = outbox;
        _api = api;
        _log = log;
        _settings = settingsStore.Load(out _);
        _configured = SettingsValidator.IsReady(_settings);
        _lastSuccessAt = null;
    }

    public event EventHandler? StateChanged;

    public AppSettings Settings => _settings.Clone();

    public AppPaths Paths => _paths;

    public void ApplySettings(AppSettings settings)
    {
        _settings = settings.Clone();
        _configured = SettingsValidator.IsReady(_settings);
        LogSetup.SetLevel(_settings.App.LogLevel);

        lock (_stateLock)
        {
            _fatalKind = null;
            _lastError = null;
            _lastErrorDetail = null;
            _connectionError = null;
        }

        _log.Information("Настройки применены: сервер {BaseUrl}, папка {Folder}", _settings.Connection.BaseUrl, _settings.Source.Folder);
        NotifyStateChanged();
    }

    public async Task StartAsync()
    {
        _lastSuccessAt = await SafeGetLastSuccessAsync();
        _loopCts = new CancellationTokenSource();
        _loopTask = Task.Run(() => LoopAsync(_loopCts.Token));
        _log.Information("Служба сбора запущена. Версия {Version}, установка {InstallId}", AppInfo.Version, _settings.InstallId);
    }

    public async Task StopAsync()
    {
        if (_loopCts is null)
        {
            return;
        }

        _log.Information("Остановка службы сбора");
        await _loopCts.CancelAsync();
        if (_loopTask is not null)
        {
            try
            {
                await _loopTask.WaitAsync(TimeSpan.FromSeconds(10));
            }
            catch (Exception ex) when (ex is TimeoutException or OperationCanceledException)
            {
                _log.Warning("Цикл синхронизации не завершился за 10 секунд");
            }
        }

        _loopCts.Dispose();
        _loopCts = null;
        _loopTask = null;
    }

    public void Pause()
    {
        lock (_stateLock)
        {
            _paused = true;
        }

        _log.Information("Синхронизация поставлена на паузу");
        NotifyStateChanged();
    }

    public void Resume()
    {
        lock (_stateLock)
        {
            _paused = false;
        }

        _log.Information("Синхронизация возобновлена");
        NotifyStateChanged();
    }

    public async Task RunNowAsync(CancellationToken ct = default)
    {
        _log.Information("Запуск синхронизации вручную");
        await RunCycleAsync("вручную", ct);
    }

    /// <summary>Снимок состояния для UI (часть данных — из БД).</summary>
    public async Task<SyncSnapshot> GetSnapshotAsync(CancellationToken ct = default)
    {
        var settings = _settings;
        OutboxStats stats;
        DbState state;

        try
        {
            stats = await _outbox.GetStatsAsync(ct);
            state = await _outbox.GetStateAsync(ct);
        }
        catch (Exception ex)
        {
            _log.Warning(ex, "Не удалось прочитать состояние очереди");
            stats = new OutboxStats();
            state = new DbState { Path = _outbox.DatabasePath };
        }

        _lastKnownPending = stats.PendingCount;

        DateTimeOffset? lastSuccess;
        string? lastError;
        string? detail;
        bool paused;
        string? drift;
        AgentStatus status;

        lock (_stateLock)
        {
            lastSuccess = _lastSuccessAt ?? stats.LastSuccessAt;
            lastError = _lastError ?? _connectionError ?? stats.LastError;
            detail = _lastErrorDetail;
            paused = _paused;
            drift = _clockDrift;
            status = ComputeStatusLocked(settings);
        }

        return new SyncSnapshot
        {
            Status = status,
            UpdatedAt = DateTimeOffset.Now,
            LastSuccessAt = lastSuccess,
            LastRunAt = _lastRunAt,
            NextRunAt = ComputeNextRunAt(),
            PendingCount = stats.PendingCount,
            SentToday = stats.SentToday,
            FilesToday = stats.FilesToday,
            RejectedCount = stats.RejectedCount,
            LastError = lastError,
            LastErrorDetail = detail,
            SourceName = string.IsNullOrWhiteSpace(state.LatestOrgName) ? "—" : state.LatestOrgName,
            DokaOrgId = string.IsNullOrWhiteSpace(settings.Source.ExpectedDokaOrgId)
                ? state.LatestDokaOrgId ?? "—"
                : settings.Source.ExpectedDokaOrgId,
            FnNumber = state.LatestFnNumber ?? "—",
            InstallId = settings.InstallId,
            Version = AppInfo.Version,
            HostName = AppInfo.HostName,
            Paused = paused,
            Configured = SettingsValidator.IsReady(settings),
            ClockDriftWarning = drift,
            DataDirectory = _paths.DataDirectory,
        };
    }

    public TimeSpan? ComputeNextRun(AppSettings? settings = null)
    {
        settings ??= _settings;
        if (!SettingsValidator.TryParseTime(settings.Schedule.DailyAt, out var daily))
        {
            return null;
        }

        var now = DateTimeOffset.Now;
        var today = new DateTimeOffset(DateTime.Today.Add(daily), TimeZoneInfo.Local.GetUtcOffset(DateTime.Today));
        var next = now < today ? today : today.AddDays(1);
        return next - now;
    }

    public DateTimeOffset? ComputeNextRunAt()
    {
        var delay = ComputeNextRun();
        return delay is null ? null : DateTimeOffset.Now + delay.Value;
    }

    public async Task<ConnectionTestResult> TestConnectionAsync(AppSettings settings, CancellationToken ct = default)
    {
        var errors = SettingsValidator.ValidateConnection(settings);
        if (errors.Count > 0)
        {
            return new ConnectionTestResult
            {
                Success = false,
                Message = string.Join(Environment.NewLine, errors),
            };
        }

        try
        {
            var state = await _outbox.GetStateAsync(ct);
            var orgId = string.IsNullOrWhiteSpace(settings.Source.ExpectedDokaOrgId)
                ? state.LatestDokaOrgId ?? string.Empty
                : settings.Source.ExpectedDokaOrgId;

            var response = await _api.SendHeartbeatAsync(
                settings.Connection.BaseUrl,
                settings.GetApiKey(),
                settings.InstallId,
                new PosHeartbeatRequest
                {
                    InstallId = settings.InstallId,
                    Version = AppInfo.Version,
                    Hostname = AppInfo.HostName,
                    Source = new PosSourceRef { DokaOrgId = orgId },
                    Status = "ok",
                    PendingReceipts = 0,
                    LastSuccessAt = _lastSuccessAt,
                    LastError = null,
                    ClockUtc = DateTimeOffset.UtcNow,
                },
                settings.Connection.TimeoutSeconds,
                ct);

            var serverTime = response.ServerTime;
            var text = serverTime is null
                ? "Подключение успешно."
                : $"Подключение успешно. Время сервера: {serverTime:dd.MM.yyyy HH:mm:ss zzz}";

            return new ConnectionTestResult { Success = true, Message = text, ServerTime = serverTime };
        }
        catch (PosApiException ex)
        {
            return new ConnectionTestResult { Success = false, Message = ex.Message };
        }
        catch (Exception ex)
        {
            return new ConnectionTestResult { Success = false, Message = "Ошибка: " + ex.Message };
        }
    }

    /// <summary>Сухой прогон: разобрать самый свежий файл и показать счётчики, ничего не отправляя.</summary>
    public async Task<DryRunResult> DryRunAsync(AppSettings settings, CancellationToken ct = default)
    {
        try
        {
            if (!Directory.Exists(settings.Source.Folder))
            {
                return new DryRunResult { Success = false, Message = $"Папка не найдена: {settings.Source.Folder}" };
            }

            var file = new DirectoryInfo(settings.Source.Folder)
                .EnumerateFiles(settings.Source.FilePattern, SearchOption.AllDirectories)
                .OrderByDescending(f => f.LastWriteTimeUtc)
                .FirstOrDefault();

            if (file is null)
            {
                return new DryRunResult
                {
                    Success = false,
                    Message = $"В папке нет файлов по маске «{settings.Source.FilePattern}».",
                };
            }

            var journal = _parser.ParseFile(file.FullName);
            var known = await _outbox.GetAllGuidsAsync(ct);
            var newReceipts = journal.Receipts.Count(r => !known.Contains(r.Guid));
            var warnings = journal.Warnings.Count + journal.Receipts.Sum(r => r.Warnings.Count);

            var note = journal.Header.DocumentType == XmlJournalParser.SalesJournalDocumentType
                ? "Файл разобран, ничего не отправлено."
                : $"Тип документа «{journal.Header.DocumentType}» — файл будет пропущен.";

            return new DryRunResult
            {
                Success = true,
                FileName = file.Name,
                Message = note,
                Receipts = journal.Receipts.Count,
                Lines = journal.LineCount,
                TotalKopecks = journal.TotalKopecks,
                NewReceipts = newReceipts,
                Duplicates = journal.Receipts.Count - newReceipts,
                Warnings = warnings,
                ExportedAt = journal.Header.ExportedAt,
            };
        }
        catch (Exception ex)
        {
            return new DryRunResult { Success = false, Message = ex.Message };
        }
    }

    private async Task LoopAsync(CancellationToken ct)
    {
        var firstCycle = true;

        while (!ct.IsCancellationRequested)
        {
            try
            {
                if (firstCycle)
                {
                    firstCycle = false;
                    if (_settings.Schedule.RunOnStartup)
                    {
                        await RunCycleAsync("старт", ct);
                    }
                }

                var now = DateTimeOffset.Now;
                bool paused;
                lock (_stateLock)
                {
                    paused = _paused;
                }

                if (!paused && IsRunDue(now))
                {
                    await RunCycleAsync("расписание", ct);
                }

                if (!paused && now - (_lastHeartbeatAt ?? DateTimeOffset.MinValue) >= TimeSpan.FromMinutes(5))
                {
                    await SendHeartbeatAsync(_settings, ct);
                }
            }
            catch (OperationCanceledException) when (ct.IsCancellationRequested)
            {
                break;
            }
            catch (Exception ex)
            {
                _log.Error(ex, "Неожиданная ошибка фонового цикла");
            }

            try
            {
                await Task.Delay(TimeSpan.FromSeconds(15), ct);
            }
            catch (OperationCanceledException)
            {
                break;
            }
        }
    }

    private bool IsRunDue(DateTimeOffset now)
    {
        if (!SettingsValidator.IsReady(_settings))
        {
            return false;
        }

        if (_lastRunAt is null)
        {
            return true;
        }

        if (!SettingsValidator.TryParseTime(_settings.Schedule.DailyAt, out var daily))
        {
            return false;
        }

        var interval = TimeSpan.FromMinutes(Math.Clamp(_settings.Schedule.RetryIntervalMinutes, 1, 1440));
        var sinceLastRun = now - _lastRunAt.Value;
        var lastSuccess = _lastSuccessAt ?? DateTimeOffset.MinValue;

        // Ежедневный запуск.
        var todayTarget = LocalAt(now, daily);
        if (now >= todayTarget && _lastRunAt < todayTarget)
        {
            return true;
        }

        // Ни одного успеха больше суток — догоняем в любое время.
        if (now - lastSuccess > TimeSpan.FromHours(24) && sinceLastRun >= interval)
        {
            return true;
        }

        // Догон в окне до RetryUntil, пока в очереди есть неотправленное.
        if (_lastKnownPending > 0 &&
            SettingsValidator.TryParseTime(_settings.Schedule.RetryUntil, out var until) &&
            InWindow(now, daily, until) &&
            sinceLastRun >= interval)
        {
            return true;
        }

        return false;
    }

    private async Task RunCycleAsync(string trigger, CancellationToken ct)
    {
        if (trigger == "вручную")
        {
            lock (_stateLock)
            {
                _fatalKind = null;
            }
        }

        if (!await _gate.WaitAsync(0, ct))
        {
            _log.Debug("Синхронизация уже выполняется, повторный запуск пропущен");
            return;
        }

        try
        {
            var settings = _settings;
            var errors = SettingsValidator.Validate(settings);
            if (errors.Count > 0)
            {
                lock (_stateLock)
                {
                    _running = false;
                    _lastError = errors[0];
                    _lastErrorDetail = string.Join(Environment.NewLine, errors);
                }

                _log.Warning("Синхронизация невозможна: настройки неполные ({Error})", errors[0]);
                NotifyStateChanged();
                return;
            }

            lock (_stateLock)
            {
                _running = true;
                _lastRunAt = DateTimeOffset.Now;
            }

            NotifyStateChanged();
            _log.Information("Начало синхронизации (триггер: {Trigger})", trigger);

            var problems = new List<string>();

            try
            {
                var scan = await ScanFolderAsync(settings, ct);
                if (scan.Problems.Count > 0)
                {
                    problems.AddRange(scan.Problems);
                }

                _log.Information(
                    "Сканирование завершено: новых файлов {Files}, чеков {Receipts}, строк {Lines}",
                    scan.NewFiles,
                    scan.NewReceipts,
                    scan.NewLines);
            }
            catch (OperationCanceledException) when (ct.IsCancellationRequested)
            {
                throw;
            }
            catch (Exception ex)
            {
                problems.Add("Папка: " + ex.Message);
                _log.Error(ex, "Ошибка чтения папки DoKa");
            }

            try
            {
                var upload = await UploadPendingAsync(settings, ct);
                if (upload.Sent > 0 || upload.Rejected > 0)
                {
                    _log.Information(
                        "Отправка завершена: чеков {Sent}, отвергнуто {Rejected}",
                        upload.Sent,
                        upload.Rejected);
                }
            }
            catch (PosApiAuthException)
            {
                throw;
            }
            catch (PosApiNotFoundException)
            {
                throw;
            }
            catch (OperationCanceledException) when (ct.IsCancellationRequested)
            {
                throw;
            }
            catch (Exception ex)
            {
                problems.Add("Отправка: " + ex.Message);
                _log.Error(ex, "Ошибка отправки чеков");
            }

            if (problems.Count == 0)
            {
                await MarkSuccessAsync(ct);
            }
            else
            {
                await MarkFailureAsync(string.Join("; ", problems), null, ct);
            }

            try
            {
                await SendHeartbeatAsync(settings, ct);
            }
            catch (PosApiAuthException ex)
            {
                await MarkFailureAsync(ex.Message, ex.ToString(), ct, fatalKind: "auth");
            }
            catch (PosApiNotFoundException ex)
            {
                await MarkFailureAsync(ex.Message, ex.ToString(), ct, fatalKind: "notfound");
            }
            catch (Exception ex)
            {
                _log.Debug(ex, "Heartbeat не отправлен");
            }
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            _log.Information("Синхронизация отменена");
        }
        catch (PosApiAuthException ex)
        {
            _log.Error("Синхронизация остановлена: {Reason}", ex.Message);
            await MarkFailureAsync(ex.Message, ex.ToString(), ct, fatalKind: "auth");
        }
        catch (PosApiNotFoundException ex)
        {
            _log.Error("Синхронизация остановлена: {Reason}", ex.Message);
            await MarkFailureAsync(ex.Message, ex.ToString(), ct, fatalKind: "notfound");
        }
        catch (Exception ex)
        {
            _log.Error(ex, "Синхронизация завершилась ошибкой");
            await MarkFailureAsync(ex.Message, ex.ToString(), ct);
        }
        finally
        {
            lock (_stateLock)
            {
                _running = false;
            }

            _gate.Release();
            NotifyStateChanged();
        }
    }

    private async Task<ScanSummary> ScanFolderAsync(AppSettings settings, CancellationToken ct)
    {
        var folder = settings.Source.Folder;
        if (!Directory.Exists(folder))
        {
            throw new DirectoryNotFoundException($"Папка DoKa не найдена: {folder}");
        }

        var summary = new ScanSummary();
        List<FileInfo> candidates;
        try
        {
            candidates = new DirectoryInfo(folder)
                .EnumerateFiles(settings.Source.FilePattern, SearchOption.AllDirectories)
                .OrderByDescending(file => file.LastWriteTimeUtc)
                .Take(MaxFilesPerCycle)
                .ToList();
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException)
        {
            throw new IOException($"Не удалось прочитать папку {folder}: {ex.Message}", ex);
        }

        _log.Debug("В папке найдено файлов по маске: {Count}", candidates.Count);
        PruneFileCache();

        DateTimeOffset? importFrom = null;
        if (!string.IsNullOrWhiteSpace(settings.Source.ImportFrom))
        {
            if (SettingsValidator.TryParseImportFrom(settings.Source.ImportFrom, out var parsed))
            {
                importFrom = parsed;
                _log.Debug("Начало импорта: {Cutoff}", parsed);
            }
            else
            {
                _log.Warning("Начало импорта указано неверно и будет проигнорировано: {Value}", settings.Source.ImportFrom);
            }
        }

        var skippedOlderThanCutoff = 0;

        foreach (var file in candidates)
        {
            ct.ThrowIfCancellationRequested();

            // DoKa может писать файл прямо сейчас — ждём следующий цикл.
            if (DateTime.UtcNow - file.LastWriteTimeUtc < StableFileAge)
            {
                _log.Debug("Файл {File} ещё пишется, отложен", file.Name);
                continue;
            }

            // Точка отсчёта: всё, что появилось до её установки, не импортируем.
            if (importFrom is not null && file.LastWriteTimeUtc < importFrom.Value.UtcDateTime)
            {
                skippedOlderThanCutoff++;
                _log.Debug(
                    "Файл {File} изменён раньше начала импорта ({Cutoff:dd.MM.yyyy HH:mm}), пропущен",
                    file.Name,
                    importFrom.Value);
                continue;
            }

            string sha;
            try
            {
                sha = await ResolveHashAsync(file, ct);
            }
            catch (Exception ex) when (ex is IOException or UnauthorizedAccessException)
            {
                _log.Warning(ex, "Не удалось прочитать файл {File}", file.Name);
                continue;
            }

            if (await _outbox.FileExistsAsync(sha, ct))
            {
                _log.Debug("Файл {File} уже обработан (sha {Sha})", file.Name, sha[..8]);
                continue;
            }

            ParsedJournal journal;
            try
            {
                journal = _parser.ParseFile(file.FullName);
            }
            catch (Exception ex)
            {
                _log.Error(ex, "Ошибка разбора файла {File}", file.Name);
                await RegisterFileProblemAsync(file, sha, FileStatus.Error, "Ошибка разбора: " + ex.Message, ct);
                continue;
            }

            if (journal.Header.DocumentType != XmlJournalParser.SalesJournalDocumentType)
            {
                _log.Warning(
                    "Файл {File} пропущен: тип документа «{Type}»",
                    file.Name,
                    journal.Header.DocumentType);
                await RegisterFileProblemAsync(
                    file,
                    sha,
                    FileStatus.Skipped,
                    $"Тип документа «{journal.Header.DocumentType}» не является журналом продаж.",
                    ct);
                continue;
            }

            var expectedOrgId = settings.Source.ExpectedDokaOrgId;
            if (expectedOrgId.Length > 0 &&
                !string.Equals(expectedOrgId, journal.Header.DokaOrgId, StringComparison.Ordinal))
            {
                var message = $"ИДорг файла {journal.Header.DokaOrgId} не совпадает с ожидаемым {expectedOrgId}. Файл не отправлен.";
                _log.Error("{Message}", message);
                summary.Problems.Add(message);
                continue;
            }

            if (journal.Header.DokaOrgId.Length == 0)
            {
                var message = $"Файл {file.Name}: отсутствует ИДорг (атрибут ИД). Файл не отправлен.";
                _log.Error("{Message}", message);
                summary.Problems.Add(message);
                continue;
            }

            var (fileId, isNew) = await _outbox.AddFileAsync(
                new OutboxFile
                {
                    Path = file.FullName,
                    Name = file.Name,
                    Sha256 = sha,
                    SizeBytes = file.Length,
                    ExportedAt = journal.Header.ExportedAt,
                    FirstSeenAt = DateTimeOffset.Now,
                    DokaOrgId = journal.Header.DokaOrgId,
                    OrganizationName = journal.Header.OrganizationName,
                    FnNumber = journal.Receipts.FirstOrDefault()?.FnNumber,
                },
                ct);

            if (!isNew)
            {
                _log.Debug("Файл {File} уже в очереди", file.Name);
                continue;
            }

            var receipts = new List<OutboxReceipt>(journal.Receipts.Count);
            foreach (var receipt in journal.Receipts)
            {
                receipts.Add(new OutboxReceipt
                {
                    Guid = receipt.Guid,
                    OccurredAt = receipt.OccurredAt,
                    Kind = receipt.Kind,
                    TotalKopecks = receipt.TotalKopecks,
                    PayloadJson = JsonSerializer.Serialize(ReceiptMapper.ToApiModel(receipt), PosJson.Options),
                });
            }

            var inserted = await _outbox.AddReceiptsAsync(fileId, receipts, ct);
            await _outbox.CompleteFileAsync(
                fileId,
                FileStatus.Parsed,
                journal.Receipts.Count,
                journal.LineCount,
                journal.TotalKopecks,
                inserted,
                error: null,
                ct);

            summary.NewFiles++;
            summary.NewReceipts += inserted;
            summary.NewLines += journal.LineCount;

            foreach (var warning in journal.Warnings)
            {
                _log.Warning("Файл {File}: {Warning}", file.Name, warning);
            }

            _log.Information(
                "Файл {File}: чеков {Receipts}, строк {Lines}, сумма {Total:0.00} ₽, новых чеков {New}, дублей {Duplicates}",
                file.Name,
                journal.Receipts.Count,
                journal.LineCount,
                journal.TotalKopecks / 100m,
                inserted,
                journal.Receipts.Count - inserted);
        }

        if (skippedOlderThanCutoff > 0)
        {
            _log.Information(
                "Пропущено файлов старше начала импорта ({Cutoff:dd.MM.yyyy HH:mm}): {Count}",
                importFrom?.LocalDateTime,
                skippedOlderThanCutoff);
        }

        return summary;
    }

    private async Task<UploadSummary> UploadPendingAsync(AppSettings settings, CancellationToken ct)
    {
        var batchSize = Math.Clamp(settings.Upload.BatchSize, 1, 100);
        var summary = new UploadSummary();

        for (var round = 0; round < MaxBatchesPerCycle; round++)
        {
            ct.ThrowIfCancellationRequested();

            var page = await _outbox.GetPendingAsync(batchSize * 2, DateTimeOffset.UtcNow, ct);
            if (page.Count == 0)
            {
                break;
            }

            var fileId = page[0].FileId;
            var batch = new List<PendingReceipt>();
            long bytes = 0;

            foreach (var item in page)
            {
                if (item.FileId != fileId)
                {
                    continue;
                }

                var itemBytes = Encoding.UTF8.GetByteCount(item.PayloadJson);
                if (batch.Count > 0 && (batch.Count >= batchSize || bytes + itemBytes > MaxBatchBytes))
                {
                    break;
                }

                batch.Add(item);
                bytes += itemBytes;
            }

            if (batch.Count == 0)
            {
                break;
            }

            var request = BuildBatchRequest(settings, batch);
            PosBatchResponse response;
            try
            {
                response = await _api.SendBatchAsync(
                    settings.Connection.BaseUrl,
                    settings.GetApiKey(),
                    settings.InstallId,
                    request,
                    settings.Connection.TimeoutSeconds,
                    ct);
            }
            catch (PosApiRejectedException ex)
            {
                var rejectedGuids = batch.Select(item => item.Guid).ToList();
                await _outbox.MarkRejectedAsync(rejectedGuids, ex.Message, ct);
                summary.Rejected += rejectedGuids.Count;
                _log.Warning(
                    "Пакет отвергнут сервером ({Count} чеков): {Reason}",
                    rejectedGuids.Count,
                    ex.Message);
                continue;
            }
            catch (PosApiTransientException ex)
            {
                var attempts = batch.Max(item => item.Attempts);
                var delay = BackoffPolicy.GetDelay(attempts, ex.RetryAfter);
                await _outbox.MarkAttemptFailedAsync(
                    batch.Select(item => item.Guid),
                    ex.Message,
                    DateTimeOffset.UtcNow + delay,
                    ct);
                throw new SyncTransientException(
                    $"{ex.Message} Повтор через {DescribeDelay(delay)}.",
                    ex);
            }

            CheckClockDrift(response.ServerTime);

            if (response.Results.Count == 0)
            {
                var delay = BackoffPolicy.GetDelay(batch.Max(item => item.Attempts));
                await _outbox.MarkAttemptFailedAsync(
                    batch.Select(item => item.Guid),
                    "Сервер не вернул результаты по чекам.",
                    DateTimeOffset.UtcNow + delay,
                    ct);
                throw new SyncTransientException("Сервер не вернул результаты по чекам.");
            }

            var results = new Dictionary<string, PosReceiptResult>(StringComparer.OrdinalIgnoreCase);
            foreach (var result in response.Results)
            {
                if (!string.IsNullOrWhiteSpace(result.Guid))
                {
                    results[result.Guid] = result;
                }
            }

            var delivered = new List<(string Guid, string Status)>();
            var rejected = new List<(string Guid, string Message)>();
            var missing = new List<PendingReceipt>();

            foreach (var item in batch)
            {
                if (!results.TryGetValue(item.Guid, out var result))
                {
                    missing.Add(item);
                    continue;
                }

                if (PosReceiptStatuses.IsDelivered(result.Status))
                {
                    delivered.Add((item.Guid, result.Status));
                    if (result.Status is PosReceiptStatuses.PendingUnmapped or PosReceiptStatuses.PendingStock)
                    {
                        _log.Warning(
                            "Чек {Guid} принят со статусом {Status}: {Message}",
                            item.Guid[..Math.Min(8, item.Guid.Length)],
                            result.Status,
                            result.Message ?? "—");
                    }
                }
                else if (string.Equals(result.Status, PosReceiptStatuses.Rejected, StringComparison.OrdinalIgnoreCase))
                {
                    rejected.Add((item.Guid, result.Message ?? "Сервер отклонил чек."));
                }
                else
                {
                    _log.Warning("Неизвестный статус чека {Status}, чек остаётся в очереди", result.Status);
                    missing.Add(item);
                }
            }

            foreach (var group in delivered.GroupBy(item => item.Status))
            {
                await _outbox.MarkSentAsync(group.Select(item => item.Guid), group.Key, ct);
            }

            if (rejected.Count > 0)
            {
                await _outbox.MarkRejectedAsync(
                    rejected.Select(item => item.Guid),
                    string.Join("; ", rejected.Select(item => item.Message).Distinct()),
                    ct);
            }

            summary.Sent += delivered.Count;
            summary.Rejected += rejected.Count;

            if (delivered.Count > 0)
            {
                _log.Information(
                    "Отправлен пакет: чеков {Count}, файл {File}, ответ {Status}",
                    delivered.Count,
                    batch[0].FileName,
                    response.Results[0].Status);
            }

            if (missing.Count > 0)
            {
                var delay = BackoffPolicy.GetDelay(missing.Max(item => item.Attempts));
                await _outbox.MarkAttemptFailedAsync(
                    missing.Select(item => item.Guid),
                    "Сервер не вернул статус по чеку.",
                    DateTimeOffset.UtcNow + delay,
                    ct);
                throw new SyncTransientException(
                    $"Сервер не вернул статус по {missing.Count} чекам. Повтор через {DescribeDelay(delay)}.");
            }
        }

        var stats = await _outbox.GetStatsAsync(ct);
        _lastKnownPending = stats.PendingCount;
        return summary;
    }

    private PosBatchRequest BuildBatchRequest(AppSettings settings, IReadOnlyList<PendingReceipt> batch)
    {
        var first = batch[0];
        var orgId = string.IsNullOrWhiteSpace(settings.Source.ExpectedDokaOrgId)
            ? first.DokaOrgId ?? string.Empty
            : settings.Source.ExpectedDokaOrgId;

        if (string.IsNullOrWhiteSpace(orgId))
        {
            throw new SyncTransientException("Не удалось определить ИДорг источника для пакета.");
        }

        var receipts = new List<PosReceipt>(batch.Count);
        foreach (var item in batch)
        {
            var receipt = JsonSerializer.Deserialize<PosReceipt>(item.PayloadJson, PosJson.Options);
            if (receipt is not null)
            {
                receipts.Add(receipt);
            }
        }

        return new PosBatchRequest
        {
            Source = new PosSourceRef { DokaOrgId = orgId },
            Agent = new PosAgentInfo
            {
                InstallId = settings.InstallId,
                Version = AppInfo.Version,
                Hostname = AppInfo.HostName,
                ClockUtc = DateTimeOffset.UtcNow,
            },
            File = new PosFileInfo
            {
                Name = first.FileName,
                Sha256 = first.Sha256,
                ExportedAt = first.ExportedAt,
            },
            Receipts = receipts,
        };
    }

    private async Task SendHeartbeatAsync(AppSettings settings, CancellationToken ct)
    {
        if (!SettingsValidator.IsReady(settings))
        {
            return;
        }

        var stats = await _outbox.GetStatsAsync(ct);
        var state = await _outbox.GetStateAsync(ct);
        var orgId = string.IsNullOrWhiteSpace(settings.Source.ExpectedDokaOrgId)
            ? state.LatestDokaOrgId ?? string.Empty
            : settings.Source.ExpectedDokaOrgId;

        if (string.IsNullOrWhiteSpace(orgId))
        {
            _log.Debug("Heartbeat не отправлен: ИДорг ещё неизвестен");
            return;
        }

        try
        {
            var response = await _api.SendHeartbeatAsync(
                settings.Connection.BaseUrl,
                settings.GetApiKey(),
                settings.InstallId,
                new PosHeartbeatRequest
                {
                    InstallId = settings.InstallId,
                    Version = AppInfo.Version,
                    Hostname = AppInfo.HostName,
                    Source = new PosSourceRef { DokaOrgId = orgId },
                    Status = _lastError is null ? "ok" : "error",
                    PendingReceipts = stats.PendingCount,
                    LastSuccessAt = _lastSuccessAt,
                    LastError = _lastError,
                    ClockUtc = DateTimeOffset.UtcNow,
                },
                settings.Connection.TimeoutSeconds,
                ct);

            _lastHeartbeatAt = DateTimeOffset.Now;
            CheckClockDrift(response.ServerTime);

            bool restored;
            lock (_stateLock)
            {
                restored = _connectionError is not null;
                _connectionError = null;
            }

            if (restored)
            {
                _log.Information("Связь с сервером восстановлена");
            }

            _log.Debug("Heartbeat отправлен, сервер ответил {ServerTime}", response.ServerTime);
        }
        catch (PosApiTransientException ex)
        {
            bool firstFailure;
            lock (_stateLock)
            {
                firstFailure = _connectionError is null;
                _connectionError = "Нет связи с сервером: " + ex.Message;
            }

            if (firstFailure)
            {
                _log.Warning("Сервер недоступен: {Reason}", ex.Message);
            }
            else
            {
                _log.Debug("Heartbeat снова не прошёл: {Reason}", ex.Message);
            }
        }
    }

    private void CheckClockDrift(DateTimeOffset? serverTime)
    {
        if (serverTime is null)
        {
            return;
        }

        var drift = DateTimeOffset.Now - serverTime.Value;
        if (Math.Abs(drift.TotalMinutes) > 5)
        {
            var text = $"Часы расходятся с сервером на {drift.TotalMinutes:0} мин.";
            if (_clockDrift != text)
            {
                _log.Warning("{Message}", text);
            }

            lock (_stateLock)
            {
                _clockDrift = text;
            }
        }
        else
        {
            lock (_stateLock)
            {
                _clockDrift = null;
            }
        }
    }

    private async Task MarkSuccessAsync(CancellationToken ct)
    {
        var now = DateTimeOffset.Now;
        var stats = await _outbox.GetStatsAsync(ct);

        lock (_stateLock)
        {
            _lastSuccessAt = now;
            _lastError = null;
            _lastErrorDetail = null;
            _fatalKind = null;
            _lastKnownPending = stats.PendingCount;
        }

        await _outbox.SetMetaAsync("last_success_at", now.ToString("O"), ct);
        await _outbox.SetMetaAsync("last_error", null, ct);
        _log.Information(
            "Синхронизация успешна. В очереди {Pending} чеков",
            stats.PendingCount);
    }

    private async Task MarkFailureAsync(string message, string? detail, CancellationToken ct, string? fatalKind = null)
    {
        lock (_stateLock)
        {
            _lastError = message;
            _lastErrorDetail = detail;
            _fatalKind = fatalKind;
        }

        try
        {
            await _outbox.SetMetaAsync("last_error", message, ct);
        }
        catch (Exception ex)
        {
            _log.Debug(ex, "Не удалось сохранить текст ошибки в БД");
        }
    }

    private AgentStatus ComputeStatusLocked(AppSettings settings)
    {
        if (!_configured || !SettingsValidator.IsReady(settings))
        {
            return AgentStatus.NotConfigured;
        }

        if (_fatalKind == "auth")
        {
            return AgentStatus.AuthError;
        }

        if (_fatalKind is not null)
        {
            return AgentStatus.Error;
        }

        if (_running)
        {
            return AgentStatus.Running;
        }

        if (_paused)
        {
            return AgentStatus.Paused;
        }

        if (_lastError is not null || _connectionError is not null)
        {
            return AgentStatus.Error;
        }

        if (_lastSuccessAt is null)
        {
            return AgentStatus.Waiting;
        }

        return AgentStatus.Idle;
    }

    private void NotifyStateChanged()
    {
        try
        {
            StateChanged?.Invoke(this, EventArgs.Empty);
        }
        catch (Exception ex)
        {
            _log.Debug(ex, "Обработчик StateChanged выбросил исключение");
        }
    }

    private async Task<string> ResolveHashAsync(FileInfo file, CancellationToken ct)
    {
        var path = file.FullName;
        if (_fileCache.TryGetValue(path, out var cached) &&
            cached.LastWriteUtc == file.LastWriteTimeUtc &&
            cached.Length == file.Length)
        {
            return cached.Sha256;
        }

        var sha = await ComputeSha256Async(path, ct);
        _fileCache[path] = new FileFingerprint(file.LastWriteTimeUtc, file.Length, sha);
        return sha;
    }

    private static async Task<string> ComputeSha256Async(string path, CancellationToken ct)
    {
        await using var stream = new FileStream(
            path,
            FileMode.Open,
            FileAccess.Read,
            FileShare.ReadWrite | FileShare.Delete,
            bufferSize: 64 * 1024,
            FileOptions.SequentialScan);

        var hash = await SHA256.HashDataAsync(stream, ct);
        return Convert.ToHexString(hash).ToLowerInvariant();
    }

    private void PruneFileCache()
    {
        if (_fileCache.Count < 500)
        {
            return;
        }

        var cutoff = DateTime.UtcNow - FileCacheTtl;
        foreach (var pair in _fileCache)
        {
            if (pair.Value.LastWriteUtc < cutoff)
            {
                _fileCache.TryRemove(pair.Key, out _);
            }
        }
    }

    private async Task RegisterFileProblemAsync(
        FileInfo file,
        string sha,
        string status,
        string message,
        CancellationToken ct)
    {
        var (fileId, isNew) = await _outbox.AddFileAsync(
            new OutboxFile
            {
                Path = file.FullName,
                Name = file.Name,
                Sha256 = sha,
                SizeBytes = file.Length,
                FirstSeenAt = DateTimeOffset.Now,
                DokaOrgId = null,
                OrganizationName = null,
            },
            ct);

        if (isNew)
        {
            await _outbox.CompleteFileAsync(fileId, status, 0, 0, 0, 0, message, ct);
        }
    }

    private async Task<DateTimeOffset?> SafeGetLastSuccessAsync()
    {
        try
        {
            return await _outbox.GetLastSuccessAtAsync();
        }
        catch (Exception ex)
        {
            _log.Warning(ex, "Не удалось прочитать время последней успешной синхронизации");
            return null;
        }
    }

    private static DateTimeOffset LocalAt(DateTimeOffset now, TimeSpan time) =>
        new(now.Date.Add(time), TimeZoneInfo.Local.GetUtcOffset(now.Date.Add(time)));

    private static bool InWindow(DateTimeOffset now, TimeSpan start, TimeSpan end)
    {
        var clock = now.TimeOfDay;
        return start <= end
            ? clock >= start && clock <= end
            : clock >= start || clock <= end;
    }

    private static string DescribeDelay(TimeSpan delay) =>
        delay.TotalMinutes >= 1
            ? $"{delay.TotalMinutes:0} мин"
            : $"{Math.Max(1, (int)delay.TotalSeconds)} с";

    public async ValueTask DisposeAsync()
    {
        await StopAsync();
        _gate.Dispose();
    }

    private sealed record FileFingerprint(DateTime LastWriteUtc, long Length, string Sha256);

    private sealed class ScanSummary
    {
        public int NewFiles { get; set; }

        public int NewReceipts { get; set; }

        public int NewLines { get; set; }

        public List<string> Problems { get; } = [];
    }

    private sealed class UploadSummary
    {
        public int Sent { get; set; }

        public int Rejected { get; set; }
    }

    private sealed class SyncTransientException : Exception
    {
        public SyncTransientException(string message, Exception? inner = null) : base(message, inner)
        {
        }
    }
}
