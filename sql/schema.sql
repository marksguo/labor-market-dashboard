-- ============================================================
-- Beyond U-3: PostgreSQL schema
-- ============================================================
-- Four normalized tables backing the dashboard. The pipeline
-- DELETEs and re-INSERTs each table on every monthly run so the
-- snapshot reflects the latest FRED release end-to-end.
-- ============================================================

DROP TABLE IF EXISTS unemployment_measures;
DROP TABLE IF EXISTS labor_force_participation;
DROP TABLE IF EXISTS epop;
DROP TABLE IF EXISTS leading_indicators;

CREATE TABLE unemployment_measures (
    id        SERIAL PRIMARY KEY,
    date      DATE NOT NULL,
    u3_rate   DECIMAL(5,2),
    u4_rate   DECIMAL(5,2),
    u5_rate   DECIMAL(5,2),
    u6_rate   DECIMAL(5,2)
);
CREATE INDEX idx_um_date ON unemployment_measures(date);

CREATE TABLE labor_force_participation (
    id    SERIAL PRIMARY KEY,
    date  DATE NOT NULL,
    lfpr  DECIMAL(5,2)
);
CREATE INDEX idx_lfpr_date ON labor_force_participation(date);

CREATE TABLE epop (
    id          SERIAL PRIMARY KEY,
    date        DATE NOT NULL,
    epop_ratio  DECIMAL(5,2)
);
CREATE INDEX idx_epop_date ON epop(date);

CREATE TABLE leading_indicators (
    id                    SERIAL PRIMARY KEY,
    date                  DATE NOT NULL,
    temp_help             DECIMAL(10,2),
    temp_help_pct_decline DECIMAL(5,2),
    quits_rate            DECIMAL(5,2),
    saving_rate           DECIMAL(5,2),
    jobless_claims        DECIMAL(10,0),
    yield_curve           DECIMAL(6,3),
    consumer_credit       DECIMAL(10,2),
    cc_delinquency        DECIMAL(5,2),
    prime_age_lfpr        DECIMAL(5,2)
);
CREATE INDEX idx_li_date ON leading_indicators(date);
