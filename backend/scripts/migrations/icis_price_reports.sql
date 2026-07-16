-- ICIS Price Reports Database Schema
-- Run this to create the icis_price_reports table

-- ================================================
-- TABLE: icis_price_reports
-- ================================================

CREATE TABLE IF NOT EXISTS icis_price_reports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    report_date DATE NOT NULL,
    
    -- Product identification
    product_category VARCHAR(50) NOT NULL,  -- 'homopolymer', 'copolymer', 'feedstock'
    product_code VARCHAR(50) NOT NULL,       -- e.g., 'PP BOPP Film', 'PP Injection', 'Propylene'
    grade VARCHAR(100),                      -- e.g., 'General Purpose', 'Random Copolymer (10≤MI≤30)'
    
    -- Pricing basis
    basis VARCHAR(100) NOT NULL,             -- e.g., 'CFR SE Asia All Origins', 'CFR China Main Ports'
    origin VARCHAR(50),                      -- e.g., 'ASEAN', 'Non-ASEAN', 'All Origins', 'China', 'Vietnam'
    
    -- Price data
    price_low FLOAT,
    price_high FLOAT,
    currency VARCHAR(10) DEFAULT 'USD',
    unit VARCHAR(20) DEFAULT 'USD/tonne',
    
    -- Price in other units
    price_low_cts_lb FLOAT,
    price_high_cts_lb FLOAT,
    
    -- Change from previous week
    change VARCHAR(20),
    change_four_weeks_ago VARCHAR(20),
    
    -- Metadata
    source VARCHAR(50) DEFAULT 'ICIS',
    source_url TEXT,
    notes TEXT,
    
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Indexes for faster queries
CREATE INDEX IF NOT EXISTS ix_icis_report_date ON icis_price_reports(report_date);
CREATE INDEX IF NOT EXISTS ix_icis_report_basis_date ON icis_price_reports(report_date, basis);
CREATE INDEX IF NOT EXISTS ix_icis_report_product_date ON icis_price_reports(report_date, product_code);
CREATE INDEX IF NOT EXISTS ix_icis_report_category ON icis_price_reports(product_category);

-- ================================================
-- SAMPLE DATA: ICIS PP Report 29 May 2026
-- ================================================

-- HOMOPOLYMER PRICES
INSERT INTO icis_price_reports (report_date, product_category, product_code, grade, basis, origin, price_low, price_high, currency, unit, price_low_cts_lb, price_high_cts_lb, change, source) VALUES
('2026-05-29', 'homopolymer', 'PP BOPP Film', NULL, 'CFR SE Asia All Origins', 'All Origins', 1240, 1365, 'USD', 'USD/tonne', 56.25, 61.92, '-40', 'ICIS'),
('2026-05-29', 'homopolymer', 'PP BOPP Film', NULL, 'CFR SE Asia Dutiable', 'Non-ASEAN', 1240, 1290, 'USD', 'USD/tonne', 56.25, 58.51, '-40', 'ICIS'),
('2026-05-29', 'homopolymer', 'PP BOPP Film', NULL, 'CFR SE Asia Non-Dutiable', 'ASEAN', 1305, 1365, 'USD', 'USD/tonne', 59.19, 61.92, '-55', 'ICIS'),
('2026-05-29', 'homopolymer', 'PP BOPP Film', NULL, 'CFR China Main Ports', 'China', 1190, 1250, 'USD', 'USD/tonne', 53.98, 56.70, '-20', 'ICIS'),
('2026-05-29', 'homopolymer', 'PP IPP Film', NULL, 'CFR SE Asia All Origins', 'All Origins', 1270, 1450, 'USD', 'USD/tonne', 57.61, 65.77, '-40', 'ICIS'),
('2026-05-29', 'homopolymer', 'PP IPP Film', NULL, 'CFR SE Asia Dutiable', 'Non-ASEAN', 1270, 1320, 'USD', 'USD/tonne', 57.61, 59.87, '-40', 'ICIS'),
('2026-05-29', 'homopolymer', 'PP IPP Film', NULL, 'CFR SE Asia Non-Dutiable', 'ASEAN', 1390, 1450, 'USD', 'USD/tonne', 63.05, 65.77, '-100', 'ICIS'),
('2026-05-29', 'homopolymer', 'PP Injection', NULL, 'CFR SE Asia All Origins', 'All Origins', 1210, 1340, 'USD', 'USD/tonne', 54.88, 60.78, '-40', 'ICIS'),
('2026-05-29', 'homopolymer', 'PP Injection', NULL, 'CFR SE Asia Dutiable', 'Non-ASEAN', 1210, 1250, 'USD', 'USD/tonne', 54.88, 56.70, '-40', 'ICIS'),
('2026-05-29', 'homopolymer', 'PP Injection', NULL, 'CFR SE Asia Non-Dutiable', 'ASEAN', 1265, 1340, 'USD', 'USD/tonne', 57.38, 60.78, '-55', 'ICIS'),
('2026-05-29', 'homopolymer', 'PP Injection', NULL, 'CFR Vietnam All Origins', 'Vietnam', 1190, 1230, 'USD', 'USD/tonne', 53.98, 55.79, 'n/c', 'ICIS'),
('2026-05-29', 'homopolymer', 'PP Injection', NULL, 'CFR China Main Ports', 'China', 1180, 1240, 'USD', 'USD/tonne', 53.52, 56.25, '-20', 'ICIS'),
('2026-05-29', 'homopolymer', 'PP Flat Yarn (Raffia)', NULL, 'CFR SE Asia All Origins', 'All Origins', 1210, 1340, 'USD', 'USD/tonne', 54.88, 60.78, '-40', 'ICIS'),
('2026-05-29', 'homopolymer', 'PP Flat Yarn (Raffia)', NULL, 'CFR SE Asia Dutiable', 'Non-ASEAN', 1210, 1250, 'USD', 'USD/tonne', 54.88, 56.70, '-40', 'ICIS'),
('2026-05-29', 'homopolymer', 'PP Flat Yarn (Raffia)', NULL, 'CFR SE Asia Non-Dutiable', 'ASEAN', 1265, 1340, 'USD', 'USD/tonne', 57.38, 60.78, '-55', 'ICIS'),
('2026-05-29', 'homopolymer', 'PP Flat Yarn (Raffia)', NULL, 'CFR Vietnam All Origins', 'Vietnam', 1190, 1230, 'USD', 'USD/tonne', 53.98, 55.79, 'n/c', 'ICIS'),
('2026-05-29', 'homopolymer', 'PP Flat Yarn (Raffia)', NULL, 'CFR China Main Ports', 'China', 1180, 1240, 'USD', 'USD/tonne', 53.52, 56.25, '-20', 'ICIS'),
('2026-05-29', 'homopolymer', 'PP Flat Yarn (Raffia)', NULL, 'FOB China Main Ports', 'China', 1180, 1230, 'USD', 'USD/tonne', 53.52, 55.79, '-30', 'ICIS');

-- COPOLYMER PRICES
INSERT INTO icis_price_reports (report_date, product_category, product_code, grade, basis, origin, price_low, price_high, currency, unit, price_low_cts_lb, price_high_cts_lb, change, source) VALUES
('2026-05-29', 'copolymer', 'PP Block Co-Polymer', 'General Purpose', 'CFR SE Asia All Origins', 'All Origins', 1320, 1450, 'USD', 'USD/tonne', 59.87, 65.77, '-20', 'ICIS'),
('2026-05-29', 'copolymer', 'PP Block Co-Polymer', 'General Purpose', 'CFR SE Asia Dutiable', 'Non-ASEAN', 1320, 1420, 'USD', 'USD/tonne', 59.87, 64.41, '-20', 'ICIS'),
('2026-05-29', 'copolymer', 'PP Block Co-Polymer', 'General Purpose', 'CFR SE Asia Non-Dutiable', 'ASEAN', 1380, 1450, 'USD', 'USD/tonne', 62.60, 65.77, '-70', 'ICIS'),
('2026-05-29', 'copolymer', 'PP Block Co-Polymer', 'General Purpose', 'CFR China Main Ports', 'China', 1280, 1320, 'USD', 'USD/tonne', 58.06, 59.87, '-20', 'ICIS'),
('2026-05-29', 'copolymer', 'PP Random Co-Polymer', 'Random Copolymer (10≤MI≤30)', 'CFR SE Asia All Origins', 'All Origins', 1380, 1590, 'USD', 'USD/tonne', 62.60, 72.12, '-20', 'ICIS'),
('2026-05-29', 'copolymer', 'PP Random Co-Polymer', 'Random Copolymer (10≤MI≤30)', 'CFR SE Asia Dutiable', 'Non-ASEAN', 1380, 1440, 'USD', 'USD/tonne', 62.60, 65.32, '-20', 'ICIS'),
('2026-05-29', 'copolymer', 'PP Random Co-Polymer', 'Random Copolymer (10≤MI≤30)', 'CFR SE Asia Non-Dutiable', 'ASEAN', 1480, 1590, 'USD', 'USD/tonne', 67.13, 72.12, 'n/c', 'ICIS'),
('2026-05-29', 'copolymer', 'PP Random Co-Polymer', 'Random Copolymer (10≤MI≤30)', 'CFR China Main Ports', 'China', 1330, 1380, 'USD', 'USD/tonne', 60.33, 62.60, 'n/c', 'ICIS');

-- FEEDSTOCK PRICES
INSERT INTO icis_price_reports (report_date, product_category, product_code, grade, basis, origin, price_low, price_high, currency, unit, price_low_cts_lb, price_high_cts_lb, change, source) VALUES
('2026-05-29', 'feedstock', 'Propylene', NULL, 'CFR NE Asia', 'NE Asia', 1155, 1200, 'USD', 'USD/tonne', 52.39, 54.43, '-15', 'ICIS');

-- ================================================
-- SUMMARY QUERIES
-- ================================================

-- Count records by category
-- SELECT product_category, COUNT(*) FROM icis_price_reports GROUP BY product_category;

-- Get all prices for a specific date
-- SELECT * FROM icis_price_reports WHERE report_date = '2026-05-29';

-- Get price comparison across regions
-- SELECT product_code, basis, origin, price_low, price_high FROM icis_price_reports 
-- WHERE report_date = '2026-05-29' AND product_code = 'PP Injection'
-- ORDER BY price_low;
