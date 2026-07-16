-- 002_create_price_unified.sql
-- Sprint 1 (rebuild POC): bảng multi-source cho giá commodity.
-- Bổ sung — không thay thế price_data (legacy forecasting vẫn chạy).
--
-- Idempotent: dùng IF NOT EXISTS.

CREATE TABLE IF NOT EXISTS price_unified (
    id                   INTEGER PRIMARY KEY AUTOINCREMENT,
    assess_date          DATE    NOT NULL,
    commodity            VARCHAR(20) NOT NULL,        -- 'pp_raffia', 'pp_injection', 'pe', 'pvc'
    grade                VARCHAR(80),                 -- 'homopolymer', 'bopp_film', 'ipp_film'
    basis                VARCHAR(80) NOT NULL,         -- 'CFR FE Asia', 'CFR China Main Ports', ...
    origin               VARCHAR(40),                 -- 'All Origins', 'ASEAN', ...
    price_low            REAL,
    price_high           REAL,
    price_mid            REAL,
    currency             VARCHAR(10) NOT NULL DEFAULT 'USD',
    unit                 VARCHAR(20) NOT NULL DEFAULT 'USD/tonne',
    source               VARCHAR(20) NOT NULL,         -- 'internal' | 'icis' | 'platt' | 'rss' | 'manual'
    source_doc_id        INTEGER,
    source_url           TEXT,
    confidence           REAL    NOT NULL DEFAULT 1.0,
    is_outlier_flagged   BOOLEAN NOT NULL DEFAULT 0,
    notes                TEXT,
    created_at           TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at           TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS ix_price_unified_date         ON price_unified (assess_date);
CREATE INDEX IF NOT EXISTS ix_price_unified_commodity    ON price_unified (commodity);
CREATE INDEX IF NOT EXISTS ix_price_unified_basis        ON price_unified (basis);
CREATE INDEX IF NOT EXISTS ix_price_unified_source       ON price_unified (source);
CREATE INDEX IF NOT EXISTS ix_price_unified_query        ON price_unified (commodity, basis, assess_date);
CREATE UNIQUE INDEX IF NOT EXISTS ux_price_unified_dedup
    ON price_unified (assess_date, commodity, basis, source, grade, origin);
