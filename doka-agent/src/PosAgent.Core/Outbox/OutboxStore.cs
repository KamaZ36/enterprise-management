using System.Globalization;
using Microsoft.Data.Sqlite;

namespace PosAgent.Core.Outbox;

/// <summary>Локальная очередь чеков. Одна БД на установку, схема версионируется через PRAGMA user_version.</summary>
public sealed class OutboxStore : IDisposable
{
    private const int CurrentSchemaVersion = 1;
    private readonly string _connectionString;

    public OutboxStore(string databasePath)
    {
        DatabasePath = Path.GetFullPath(databasePath);
        Directory.CreateDirectory(Path.GetDirectoryName(DatabasePath)!);
        _connectionString = new SqliteConnectionStringBuilder
        {
            DataSource = DatabasePath,
            Mode = SqliteOpenMode.ReadWriteCreate,
            Pooling = true,
            DefaultTimeout = 15,
        }.ToString();
    }

    public string DatabasePath { get; }

    public void Initialize()
    {
        using var connection = OpenConnection();
        Execute(connection, "PRAGMA journal_mode=WAL;");
        Execute(connection, "PRAGMA foreign_keys=ON;");
        Execute(connection, "PRAGMA busy_timeout=5000;");

        var version = Convert.ToInt32(ExecuteScalar(connection, "PRAGMA user_version;"), CultureInfo.InvariantCulture);
        if (version < 1)
        {
            using var transaction = connection.BeginTransaction();
            Execute(connection, transaction, """
                CREATE TABLE IF NOT EXISTS files (
                    id             INTEGER PRIMARY KEY AUTOINCREMENT,
                    path           TEXT    NOT NULL,
                    name           TEXT    NOT NULL,
                    sha256         TEXT    NOT NULL UNIQUE,
                    size_bytes     INTEGER NOT NULL,
                    exported_at    TEXT,
                    first_seen_at  TEXT    NOT NULL,
                    processed_at   TEXT,
                    status         TEXT    NOT NULL,
                    error          TEXT,
                    doka_org_id    TEXT,
                    org_name       TEXT,
                    fn_number      TEXT,
                    receipts_count INTEGER NOT NULL DEFAULT 0,
                    lines_count    INTEGER NOT NULL DEFAULT 0,
                    total_kopecks  INTEGER NOT NULL DEFAULT 0,
                    new_receipts   INTEGER NOT NULL DEFAULT 0
                );
                """);

            Execute(connection, transaction, """
                CREATE TABLE IF NOT EXISTS receipts (
                    guid            TEXT PRIMARY KEY,
                    file_id         INTEGER NOT NULL REFERENCES files(id),
                    occurred_at     TEXT    NOT NULL,
                    kind            TEXT    NOT NULL,
                    total_kopecks   INTEGER NOT NULL,
                    payload_json    TEXT    NOT NULL,
                    status          TEXT    NOT NULL,
                    server_status   TEXT,
                    attempts        INTEGER NOT NULL DEFAULT 0,
                    last_error      TEXT,
                    next_attempt_at TEXT,
                    sent_at         TEXT
                );
                """);

            Execute(connection, transaction, """
                CREATE TABLE IF NOT EXISTS meta (
                    key   TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );
                """);

            Execute(connection, transaction, "CREATE INDEX IF NOT EXISTS ix_receipts_status_next ON receipts(status, next_attempt_at);");
            Execute(connection, transaction, "CREATE INDEX IF NOT EXISTS ix_receipts_file ON receipts(file_id);");
            Execute(connection, transaction, "CREATE INDEX IF NOT EXISTS ix_files_seen ON files(first_seen_at);");
            Execute(connection, transaction, $"PRAGMA user_version={CurrentSchemaVersion};");
            transaction.Commit();
        }
    }

    public async Task<(long Id, bool IsNew)> AddFileAsync(OutboxFile file, CancellationToken ct = default)
    {
        await using var connection = await OpenConnectionAsync(ct);

        var existing = await ScalarAsync(connection, "SELECT id FROM files WHERE sha256=$sha;", ct, ("$sha", file.Sha256));
        if (existing is not null)
        {
            return (Convert.ToInt64(existing, CultureInfo.InvariantCulture), false);
        }

        await using var command = connection.CreateCommand();
        command.CommandText = """
            INSERT INTO files (path, name, sha256, size_bytes, exported_at, first_seen_at, status, doka_org_id, org_name, fn_number)
            VALUES ($path, $name, $sha, $size, $exported, $seen, $status, $org, $orgName, $fn)
            RETURNING id;
            """;
        command.Parameters.AddWithValue("$path", file.Path);
        command.Parameters.AddWithValue("$name", file.Name);
        command.Parameters.AddWithValue("$sha", file.Sha256);
        command.Parameters.AddWithValue("$size", file.SizeBytes);
        command.Parameters.AddWithValue("$exported", (object?)ToDb(file.ExportedAt) ?? DBNull.Value);
        command.Parameters.AddWithValue("$seen", ToDb(file.FirstSeenAt));
        command.Parameters.AddWithValue("$status", FileStatus.New);
        command.Parameters.AddWithValue("$org", (object?)file.DokaOrgId ?? DBNull.Value);
        command.Parameters.AddWithValue("$orgName", (object?)file.OrganizationName ?? DBNull.Value);
        command.Parameters.AddWithValue("$fn", (object?)file.FnNumber ?? DBNull.Value);

        var id = await command.ExecuteScalarAsync(ct);
        return (Convert.ToInt64(id, CultureInfo.InvariantCulture), true);
    }

    public async Task<int> AddReceiptsAsync(long fileId, IReadOnlyCollection<OutboxReceipt> receipts, CancellationToken ct = default)
    {
        if (receipts.Count == 0)
        {
            return 0;
        }

        await using var connection = await OpenConnectionAsync(ct);
        await using var transaction = (SqliteTransaction)await connection.BeginTransactionAsync(ct);
        var inserted = 0;

        await using var command = connection.CreateCommand();
        command.Transaction = transaction;
        command.CommandText = """
            INSERT OR IGNORE INTO receipts (guid, file_id, occurred_at, kind, total_kopecks, payload_json, status)
            VALUES ($guid, $file, $occurred, $kind, $total, $payload, 'pending');
            """;
        var pGuid = command.Parameters.Add("$guid", SqliteType.Text);
        var pFile = command.Parameters.Add("$file", SqliteType.Integer);
        var pOccurred = command.Parameters.Add("$occurred", SqliteType.Text);
        var pKind = command.Parameters.Add("$kind", SqliteType.Text);
        var pTotal = command.Parameters.Add("$total", SqliteType.Integer);
        var pPayload = command.Parameters.Add("$payload", SqliteType.Text);

        foreach (var receipt in receipts)
        {
            pGuid.Value = receipt.Guid;
            pFile.Value = fileId;
            pOccurred.Value = ToDb(receipt.OccurredAt);
            pKind.Value = receipt.Kind;
            pTotal.Value = receipt.TotalKopecks;
            pPayload.Value = receipt.PayloadJson;
            inserted += await command.ExecuteNonQueryAsync(ct);
        }

        await transaction.CommitAsync(ct);
        return inserted;
    }

    public async Task CompleteFileAsync(
        long fileId,
        string status,
        int receiptsCount,
        int linesCount,
        long totalKopecks,
        int newReceipts,
        string? error = null,
        CancellationToken ct = default)
    {
        await using var connection = await OpenConnectionAsync(ct);
        await using var command = connection.CreateCommand();
        command.CommandText = """
            UPDATE files
               SET status=$status,
                   error=$error,
                   processed_at=$processed,
                   receipts_count=$receipts,
                   lines_count=$lines,
                   total_kopecks=$total,
                   new_receipts=$new
             WHERE id=$id;
            """;
        command.Parameters.AddWithValue("$status", status);
        command.Parameters.AddWithValue("$error", (object?)error ?? DBNull.Value);
        command.Parameters.AddWithValue("$processed", ToDb(DateTimeOffset.UtcNow));
        command.Parameters.AddWithValue("$receipts", receiptsCount);
        command.Parameters.AddWithValue("$lines", linesCount);
        command.Parameters.AddWithValue("$total", totalKopecks);
        command.Parameters.AddWithValue("$new", newReceipts);
        command.Parameters.AddWithValue("$id", fileId);
        await command.ExecuteNonQueryAsync(ct);
    }

    public async Task<bool> FileExistsAsync(string sha256, CancellationToken ct = default)
    {
        await using var connection = await OpenConnectionAsync(ct);
        var value = await ScalarAsync(connection, "SELECT 1 FROM files WHERE sha256=$sha LIMIT 1;", ct, ("$sha", sha256));
        return value is not null;
    }

    public async Task<IReadOnlyList<PendingReceipt>> GetPendingAsync(int limit, DateTimeOffset now, CancellationToken ct = default)
    {
        await using var connection = await OpenConnectionAsync(ct);
        await using var command = connection.CreateCommand();
        command.CommandText = """
            SELECT r.guid, r.file_id, r.payload_json, r.attempts, f.name, f.sha256, f.exported_at, f.doka_org_id, f.org_name
              FROM receipts r
              JOIN files f ON f.id = r.file_id
             WHERE r.status='pending'
               AND (r.next_attempt_at IS NULL OR r.next_attempt_at <= $now)
             ORDER BY r.occurred_at, r.rowid
             LIMIT $limit;
            """;
        command.Parameters.AddWithValue("$now", ToDb(now));
        command.Parameters.AddWithValue("$limit", limit);

        var result = new List<PendingReceipt>();
        await using var reader = await command.ExecuteReaderAsync(ct);
        while (await reader.ReadAsync(ct))
        {
            result.Add(new PendingReceipt
            {
                Guid = reader.GetString(0),
                FileId = reader.GetInt64(1),
                PayloadJson = reader.GetString(2),
                Attempts = reader.GetInt32(3),
                FileName = reader.GetString(4),
                Sha256 = reader.GetString(5),
                ExportedAt = FromDb(reader.IsDBNull(6) ? null : reader.GetString(6)),
                DokaOrgId = reader.IsDBNull(7) ? null : reader.GetString(7),
                OrganizationName = reader.IsDBNull(8) ? null : reader.GetString(8),
            });
        }

        return result;
    }

    public async Task MarkSentAsync(IEnumerable<string> guids, string serverStatus, CancellationToken ct = default)
    {
        var list = guids.ToList();
        if (list.Count == 0)
        {
            return;
        }

        await using var connection = await OpenConnectionAsync(ct);
        await using var command = connection.CreateCommand();
        var names = AddGuidParameters(command, list);
        command.CommandText = $"""
            UPDATE receipts
               SET status='sent',
                   server_status=$server,
                   sent_at=$sent,
                   last_error=NULL,
                   next_attempt_at=NULL
             WHERE guid IN ({names});
            """;
        command.Parameters.AddWithValue("$server", serverStatus);
        command.Parameters.AddWithValue("$sent", ToDb(DateTimeOffset.UtcNow));
        await command.ExecuteNonQueryAsync(ct);
    }

    public async Task MarkRejectedAsync(IEnumerable<string> guids, string error, CancellationToken ct = default)
    {
        var list = guids.ToList();
        if (list.Count == 0)
        {
            return;
        }

        await using var connection = await OpenConnectionAsync(ct);
        await using var command = connection.CreateCommand();
        var names = AddGuidParameters(command, list);
        command.CommandText = $"""
            UPDATE receipts
               SET status='rejected',
                   last_error=$error,
                   next_attempt_at=NULL
             WHERE guid IN ({names});
            """;
        command.Parameters.AddWithValue("$error", Truncate(error, 2000));
        await command.ExecuteNonQueryAsync(ct);
    }

    public async Task MarkAttemptFailedAsync(
        IEnumerable<string> guids,
        string error,
        DateTimeOffset nextAttemptAt,
        CancellationToken ct = default)
    {
        var list = guids.ToList();
        if (list.Count == 0)
        {
            return;
        }

        await using var connection = await OpenConnectionAsync(ct);
        await using var command = connection.CreateCommand();
        var names = AddGuidParameters(command, list);
        command.CommandText = $"""
            UPDATE receipts
               SET attempts = attempts + 1,
                   last_error = $error,
                   next_attempt_at = $next
             WHERE guid IN ({names});
            """;
        command.Parameters.AddWithValue("$error", Truncate(error, 2000));
        command.Parameters.AddWithValue("$next", ToDb(nextAttemptAt));
        await command.ExecuteNonQueryAsync(ct);
    }

    public async Task<HashSet<string>> GetAllGuidsAsync(CancellationToken ct = default)
    {
        await using var connection = await OpenConnectionAsync(ct);
        await using var command = connection.CreateCommand();
        command.CommandText = "SELECT guid FROM receipts;";
        var result = new HashSet<string>(StringComparer.Ordinal);
        await using var reader = await command.ExecuteReaderAsync(ct);
        while (await reader.ReadAsync(ct))
        {
            result.Add(reader.GetString(0));
        }

        return result;
    }

    public async Task<OutboxStats> GetStatsAsync(CancellationToken ct = default)
    {
        await using var connection = await OpenConnectionAsync(ct);

        var pending = Convert.ToInt32(
            await ScalarAsync(connection, "SELECT COUNT(*) FROM receipts WHERE status='pending';", ct),
            CultureInfo.InvariantCulture);
        var rejected = Convert.ToInt32(
            await ScalarAsync(connection, "SELECT COUNT(*) FROM receipts WHERE status='rejected';", ct),
            CultureInfo.InvariantCulture);

        var todayStart = ToDb(new DateTimeOffset(DateTime.Today, TimeZoneInfo.Local.GetUtcOffset(DateTime.Today)));
        var sentToday = Convert.ToInt32(
            await ScalarAsync(connection, "SELECT COUNT(*) FROM receipts WHERE status='sent' AND sent_at >= $start;", ct, ("$start", todayStart)),
            CultureInfo.InvariantCulture);
        var filesToday = Convert.ToInt32(
            await ScalarAsync(connection, "SELECT COUNT(*) FROM files WHERE first_seen_at >= $start;", ct, ("$start", todayStart)),
            CultureInfo.InvariantCulture);
        var lastSuccess = await ScalarAsync(connection, "SELECT value FROM meta WHERE key='last_success_at';", ct);
        var lastError = await ScalarAsync(connection, "SELECT value FROM meta WHERE key='last_error';", ct);

        return new OutboxStats
        {
            PendingCount = pending,
            RejectedCount = rejected,
            SentToday = sentToday,
            FilesToday = filesToday,
            LastSuccessAt = FromDb(lastSuccess as string),
            LastError = lastError as string,
        };
    }

    public async Task<IReadOnlyList<FileListItem>> GetFilesAsync(int limit = 200, CancellationToken ct = default)
    {
        await using var connection = await OpenConnectionAsync(ct);
        await using var command = connection.CreateCommand();
        command.CommandText = """
            SELECT id, name, path, sha256, size_bytes, exported_at, first_seen_at, status, error,
                   receipts_count, lines_count, total_kopecks, new_receipts
              FROM files
             ORDER BY first_seen_at DESC, id DESC
             LIMIT $limit;
            """;
        command.Parameters.AddWithValue("$limit", limit);

        var result = new List<FileListItem>();
        await using var reader = await command.ExecuteReaderAsync(ct);
        while (await reader.ReadAsync(ct))
        {
            result.Add(new FileListItem
            {
                Id = reader.GetInt64(0),
                Name = reader.GetString(1),
                Path = reader.GetString(2),
                Sha256 = reader.GetString(3),
                SizeBytes = reader.GetInt64(4),
                ExportedAt = FromDb(reader.IsDBNull(5) ? null : reader.GetString(5)),
                FirstSeenAt = FromDb(reader.GetString(6)) ?? DateTimeOffset.MinValue,
                Status = reader.GetString(7),
                Error = reader.IsDBNull(8) ? null : reader.GetString(8),
                ReceiptsCount = reader.GetInt32(9),
                LinesCount = reader.GetInt32(10),
                TotalKopecks = reader.GetInt64(11),
                NewReceipts = reader.GetInt32(12),
            });
        }

        return result;
    }

    public async Task<IReadOnlyList<ReceiptRow>> GetReceiptRowsAsync(int limit = 500, CancellationToken ct = default)
    {
        await using var connection = await OpenConnectionAsync(ct);
        await using var command = connection.CreateCommand();
        command.CommandText = """
            SELECT guid, file_id, occurred_at, kind, total_kopecks, status, server_status, attempts, last_error, sent_at
              FROM receipts
             ORDER BY occurred_at DESC
             LIMIT $limit;
            """;
        command.Parameters.AddWithValue("$limit", limit);

        var result = new List<ReceiptRow>();
        await using var reader = await command.ExecuteReaderAsync(ct);
        while (await reader.ReadAsync(ct))
        {
            result.Add(new ReceiptRow
            {
                Guid = reader.GetString(0),
                FileId = reader.GetInt64(1),
                OccurredAt = FromDb(reader.GetString(2)) ?? DateTimeOffset.MinValue,
                Kind = reader.GetString(3),
                TotalKopecks = reader.GetInt64(4),
                Status = reader.GetString(5),
                ServerStatus = reader.IsDBNull(6) ? null : reader.GetString(6),
                Attempts = reader.GetInt32(7),
                LastError = reader.IsDBNull(8) ? null : reader.GetString(8),
                SentAt = FromDb(reader.IsDBNull(9) ? null : reader.GetString(9)),
            });
        }

        return result;
    }

    public async Task<int> ResetFailedAsync(CancellationToken ct = default)
    {
        await using var connection = await OpenConnectionAsync(ct);
        await using var command = connection.CreateCommand();
        command.CommandText = """
            UPDATE receipts
               SET status='pending',
                   next_attempt_at=NULL
             WHERE status='rejected'
                OR (status='pending' AND last_error IS NOT NULL);
            """;
        return await command.ExecuteNonQueryAsync(ct);
    }

    public async Task<DateTimeOffset?> GetLastSuccessAtAsync(CancellationToken ct = default)
    {
        await using var connection = await OpenConnectionAsync(ct);
        var value = await ScalarAsync(connection, "SELECT value FROM meta WHERE key='last_success_at';", ct);
        return FromDb(value as string);
    }

    public async Task SetMetaAsync(string key, string? value, CancellationToken ct = default)
    {
        await using var connection = await OpenConnectionAsync(ct);
        await using var command = connection.CreateCommand();
        if (value is null)
        {
            command.CommandText = "DELETE FROM meta WHERE key=$key;";
            command.Parameters.AddWithValue("$key", key);
        }
        else
        {
            command.CommandText = "INSERT INTO meta(key, value) VALUES($key, $value) ON CONFLICT(key) DO UPDATE SET value=excluded.value;";
            command.Parameters.AddWithValue("$key", key);
            command.Parameters.AddWithValue("$value", value);
        }

        await command.ExecuteNonQueryAsync(ct);
    }

    public async Task<DbState> GetStateAsync(CancellationToken ct = default)
    {
        await using var connection = await OpenConnectionAsync(ct);

        var version = Convert.ToInt32(await ScalarAsync(connection, "PRAGMA user_version;", ct), CultureInfo.InvariantCulture);
        var files = Convert.ToInt32(await ScalarAsync(connection, "SELECT COUNT(*) FROM files;", ct), CultureInfo.InvariantCulture);
        var receipts = Convert.ToInt32(await ScalarAsync(connection, "SELECT COUNT(*) FROM receipts;", ct), CultureInfo.InvariantCulture);
        var pending = Convert.ToInt32(await ScalarAsync(connection, "SELECT COUNT(*) FROM receipts WHERE status='pending';", ct), CultureInfo.InvariantCulture);

        string? orgName = null;
        string? orgId = null;
        string? fn = null;
        await using (var command = connection.CreateCommand())
        {
            command.CommandText = """
                SELECT org_name, doka_org_id, fn_number FROM files
                 WHERE org_name IS NOT NULL
                 ORDER BY id DESC LIMIT 1;
                """;
            await using var reader = await command.ExecuteReaderAsync(ct);
            if (await reader.ReadAsync(ct))
            {
                orgName = reader.IsDBNull(0) ? null : reader.GetString(0);
                orgId = reader.IsDBNull(1) ? null : reader.GetString(1);
                fn = reader.IsDBNull(2) ? null : reader.GetString(2);
            }
        }

        long size = 0;
        foreach (var suffix in new[] { string.Empty, "-wal", "-shm" })
        {
            try
            {
                var info = new FileInfo(DatabasePath + suffix);
                if (info.Exists)
                {
                    size += info.Length;
                }
            }
            catch (IOException)
            {
                // Файл может быть занят — размер не критичен.
            }
        }

        return new DbState
        {
            Path = DatabasePath,
            SizeBytes = size,
            UserVersion = version,
            FilesCount = files,
            ReceiptsCount = receipts,
            PendingCount = pending,
            LatestOrgName = orgName,
            LatestDokaOrgId = orgId,
            LatestFnNumber = fn,
        };
    }

    public void Dispose()
    {
        SqliteConnection.ClearAllPools();
    }

    private SqliteConnection OpenConnection()
    {
        var connection = new SqliteConnection(_connectionString);
        connection.Open();
        return connection;
    }

    private async Task<SqliteConnection> OpenConnectionAsync(CancellationToken ct)
    {
        var connection = new SqliteConnection(_connectionString);
        await connection.OpenAsync(ct);
        return connection;
    }

    private static void Execute(SqliteConnection connection, string sql)
    {
        using var command = connection.CreateCommand();
        command.CommandText = sql;
        command.ExecuteNonQuery();
    }

    private static void Execute(SqliteConnection connection, SqliteTransaction transaction, string sql)
    {
        using var command = connection.CreateCommand();
        command.Transaction = transaction;
        command.CommandText = sql;
        command.ExecuteNonQuery();
    }

    private static object? ExecuteScalar(SqliteConnection connection, string sql)
    {
        using var command = connection.CreateCommand();
        command.CommandText = sql;
        return command.ExecuteScalar();
    }

    private static async Task<object?> ScalarAsync(
        SqliteConnection connection,
        string sql,
        CancellationToken ct,
        params (string Name, object Value)[] parameters)
    {
        await using var command = connection.CreateCommand();
        command.CommandText = sql;
        foreach (var (name, value) in parameters)
        {
            command.Parameters.AddWithValue(name, value);
        }

        return await command.ExecuteScalarAsync(ct);
    }

    private static string AddGuidParameters(SqliteCommand command, IReadOnlyList<string> guids)
    {
        var names = new string[guids.Count];
        for (var i = 0; i < guids.Count; i++)
        {
            names[i] = "$g" + i.ToString(CultureInfo.InvariantCulture);
            command.Parameters.AddWithValue(names[i], guids[i]);
        }

        return string.Join(", ", names);
    }

    private static string ToDb(DateTimeOffset value) =>
        value.ToUniversalTime().ToString("O", CultureInfo.InvariantCulture);

    private static string? ToDb(DateTimeOffset? value) => value is null ? null : ToDb(value.Value);

    private static DateTimeOffset? FromDb(string? value)
    {
        if (string.IsNullOrWhiteSpace(value))
        {
            return null;
        }

        return DateTimeOffset.TryParse(
            value,
            CultureInfo.InvariantCulture,
            DateTimeStyles.RoundtripKind,
            out var parsed)
            ? parsed
            : null;
    }

    private static string Truncate(string value, int max) =>
        value.Length <= max ? value : value[..max];
}
