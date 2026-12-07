-- Operations log, kept across data reloads.
--
-- Unlike db/schema.sql, this file never drops anything: it creates the log
-- tables on the first run only. It is applied by the load, the backup and the
-- restore commands.

CREATE TABLE IF NOT EXISTS backup_log (
    backup_id         BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    started_at        TIMESTAMPTZ NOT NULL,
    duration_seconds  NUMERIC(8, 1) NOT NULL,
    file_name         TEXT,
    size_bytes        BIGINT,
    sales_count       INTEGER,
    revenue           NUMERIC(12, 2),
    succeeded         BOOLEAN NOT NULL,
    message           TEXT NOT NULL,
    removed_at        TIMESTAMPTZ
);

COMMENT ON TABLE backup_log IS 'One row per backup: file, size, restore check result; not included in the backups.';
COMMENT ON COLUMN backup_log.file_name IS 'Backup file in backups/; empty when the dump failed.';
COMMENT ON COLUMN backup_log.succeeded IS 'True when the dump succeeded and its restore check found the same data.';
COMMENT ON COLUMN backup_log.removed_at IS 'When the file was deleted by the retention policy; empty while it is kept.';

CREATE TABLE IF NOT EXISTS import_log (
    import_id        BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    imported_at      TIMESTAMPTZ NOT NULL,
    file_name        TEXT NOT NULL,
    rows_read        INTEGER NOT NULL,
    rows_loaded      INTEGER NOT NULL,
    rows_corrected   INTEGER NOT NULL,
    rows_rejected    INTEGER NOT NULL,
    rows_duplicate   INTEGER NOT NULL,
    succeeded        BOOLEAN NOT NULL,
    message          TEXT NOT NULL
);

-- Rows of an imported file that were not loaded, as they appear in the file.
CREATE TABLE IF NOT EXISTS import_rejects (
    import_reject_id       BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    import_id              BIGINT NOT NULL,
    line_number            INTEGER NOT NULL,
    source_transaction_id  TEXT,
    item                   TEXT,
    quantity               TEXT,
    unit_price             TEXT,
    total_amount           TEXT,
    payment_method         TEXT,
    location               TEXT,
    transaction_date       TEXT,
    reject_reason          TEXT NOT NULL,

    CONSTRAINT import_rejects_import_known FOREIGN KEY (import_id)
        REFERENCES import_log (import_id) ON DELETE CASCADE
);

COMMENT ON TABLE import_log IS 'One row per imported file: rows read, loaded, rejected and duplicate.';
COMMENT ON COLUMN import_log.rows_corrected IS 'Loaded rows that held an invalid value, completed by the cleaning rules.';
COMMENT ON COLUMN import_log.succeeded IS 'False when the file could not be read or loaded; nothing is loaded then.';
COMMENT ON TABLE import_rejects IS 'Rows of the imported files that were not loaded, with the reason.';
COMMENT ON COLUMN import_rejects.line_number IS 'Line in the file, the header being line 1.';

-- The application reads the logs. Its role is created by the load and by the
-- restore command; a backup may run before it exists.
DO $$
BEGIN
    IF EXISTS (SELECT FROM pg_roles WHERE rolname = 'cafe_app') THEN
        GRANT SELECT ON backup_log, import_log, import_rejects TO cafe_app;
    END IF;
END
$$;
