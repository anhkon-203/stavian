-- 003_create_alert_log.sql
-- Sprint 1 (rebuild POC): log real-time alerts.
-- Bổ sung.

CREATE TABLE IF NOT EXISTS alert_log (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at       TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    alert_type       VARCHAR(40) NOT NULL,
    severity         VARCHAR(10) NOT NULL,
    target_commodity VARCHAR(20),
    target_country   VARCHAR(40),
    target_basis     VARCHAR(80),
    current_value    REAL,
    threshold_value  REAL,
    delta_pct        REAL,
    message          TEXT    NOT NULL,
    acknowledged     BOOLEAN NOT NULL DEFAULT 0,
    acknowledged_at  TIMESTAMP
);

CREATE INDEX IF NOT EXISTS ix_alert_log_created     ON alert_log (created_at);
CREATE INDEX IF NOT EXISTS ix_alert_log_type        ON alert_log (alert_type);
CREATE INDEX IF NOT EXISTS ix_alert_log_open        ON alert_log (acknowledged, created_at);
