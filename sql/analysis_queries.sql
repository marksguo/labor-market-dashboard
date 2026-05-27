-- ============================================================
-- Beyond U-3: Key analysis queries
-- ============================================================

-- ────────────────────────────────────────────────────────────
-- 1. U-3 / U-6 gap by economic period
--    Quantifies how much "hidden" labor stress U-3 misses
-- ────────────────────────────────────────────────────────────
SELECT
    CASE
        WHEN date BETWEEN '2007-12-01' AND '2009-06-30' THEN 'Great Recession'
        WHEN date BETWEEN '2020-02-01' AND '2020-04-30' THEN 'COVID Shock'
        WHEN date BETWEEN '2001-03-01' AND '2001-11-30' THEN 'Dot-com Recession'
        ELSE                                                  'Normal Period'
    END AS period,
    ROUND(AVG(u6_rate - u3_rate), 2) AS avg_gap_pts,
    COUNT(*)                          AS months
FROM unemployment_measures
GROUP BY 1
ORDER BY avg_gap_pts DESC;

-- Result:
--   Great Recession   | 5.37 pts | 19 months
--   COVID Shock       | 5.33 pts |  3 months
--   Normal Period     | 4.42 pts | ~340 months
--   Dot-com Recession | 4.18 pts |  9 months


-- ────────────────────────────────────────────────────────────
-- 2. Pre-COVID baseline averages — reference lines for the dash
-- ────────────────────────────────────────────────────────────
SELECT
    ROUND(AVG(quits_rate),  2) AS avg_quits_pre_covid,    -- 1.91%
    ROUND(AVG(saving_rate), 2) AS avg_saving_pre_covid    -- 5.40%
FROM leading_indicators
WHERE date < '2020-01-01';


-- ────────────────────────────────────────────────────────────
-- 3. Rolling 12-month average of U3/U6 gap with window function
--    Smooths month-to-month noise to surface trend changes
-- ────────────────────────────────────────────────────────────
SELECT
    date,
    u6_rate - u3_rate AS gap,
    ROUND(AVG(u6_rate - u3_rate) OVER (
        ORDER BY date
        ROWS BETWEEN 11 PRECEDING AND CURRENT ROW
    ), 2) AS gap_ma12
FROM unemployment_measures
ORDER BY date DESC
LIMIT 24;


-- ────────────────────────────────────────────────────────────
-- 4. Temp help peak detection — leading indicator state
-- ────────────────────────────────────────────────────────────
WITH peak AS (
    SELECT MAX(temp_help) AS peak_val
    FROM   leading_indicators
)
SELECT
    li.date,
    li.temp_help,
    peak.peak_val,
    ROUND(((peak.peak_val - li.temp_help) / peak.peak_val * 100)::numeric, 1) AS pct_decline
FROM       leading_indicators li
CROSS JOIN peak
ORDER BY   li.date DESC
LIMIT 12;


-- ────────────────────────────────────────────────────────────
-- 5. Yield curve inversion windows (10Y < 2Y)
-- ────────────────────────────────────────────────────────────
SELECT
    date,
    yield_curve,
    CASE WHEN yield_curve < 0 THEN 'inverted' ELSE 'normal' END AS state
FROM   leading_indicators
WHERE  yield_curve IS NOT NULL
ORDER BY date DESC
LIMIT 36;


-- ────────────────────────────────────────────────────────────
-- 6. Multi-indicator latest snapshot — single-row dashboard ping
-- ────────────────────────────────────────────────────────────
SELECT
    li.date,
    li.quits_rate,
    li.saving_rate,
    li.yield_curve,
    li.temp_help_pct_decline,
    li.prime_age_lfpr,
    um.u3_rate,
    um.u6_rate,
    (um.u6_rate - um.u3_rate) AS current_gap
FROM   leading_indicators   li
JOIN   unemployment_measures um USING (date)
ORDER BY li.date DESC
LIMIT 1;
