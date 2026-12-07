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

-- The application reads the log. Its role is created by the load and by the
-- restore command; a backup may run before it exists.
DO $$
BEGIN
    IF EXISTS (SELECT FROM pg_roles WHERE rolname = 'cafe_app') THEN
        GRANT SELECT ON backup_log TO cafe_app;
    END IF;
END
$$;
