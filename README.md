# Beyond U-3: A Comprehensive Labor Market Dashboard

[![Python](https://img.shields.io/badge/python-3.x-blue.svg)](https://www.python.org/)
[![PostgreSQL](https://img.shields.io/badge/database-PostgreSQL%2018-336791.svg)](https://www.postgresql.org/)
[![Tableau Public](https://img.shields.io/badge/visualization-Tableau%20Public-e97627.svg)](https://public.tableau.com/app/profile/guomarks)
[![FRED API](https://img.shields.io/badge/data-FRED%20API-red.svg)](https://fred.stlouisfed.org/)

**Live Dashboard:** [Tableau Public](https://public.tableau.com/app/profile/guomarks)
**Portfolio:** [marksguo.github.io](https://marksguo.github.io/)

An automated macroeconomic dashboard that quantifies how the official U-3 unemployment rate systematically understates labor market stress — and tracks the leading indicators that actually signal turning points.

---

## The Thesis

The headline U-3 unemployment rate (currently 4.3%, April 2026) excludes three critical groups:
- **Discouraged workers** who stopped looking for jobs
- **Marginally attached workers** who want work but haven't searched recently
- **Involuntary part-time workers** who want full-time employment but can't find it

The BLS U-6 rate, which includes all three groups, currently sits at **8.2%** — nearly double U-3. This project builds the data infrastructure to track that gap historically, contextualize it against recessions, and monitor the forward-looking indicators that turn before U-3 does.

---

## Key Findings

| Metric       | Normal Periods | Great Recession | COVID        | Current   |
|--------------|----------------|-----------------|--------------|-----------|
| U-3/U-6 Gap  | 4.42 pts avg   | 5.37 pts avg    | 5.33 pts avg | 3.9 pts   |

| Leading Indicator       | Signal                                                                   | Status                       |
|-------------------------|--------------------------------------------------------------------------|------------------------------|
| Temp Help Employment    | Down 21.4% from Mar 2022 peak (3,161K → 2,485K)                          | 🔴 Warning                   |
| Yield Curve (10Y–2Y)    | Recently uninverted to +0.52% after longest inversion since 1980s        | 🔴 Recession window open     |
| Personal Saving Rate    | 3.6% vs pre-COVID avg of 5.40% — consumer buffer depleted                | 🟠 Stress                    |
| Quits Rate              | Collapsed 33% from peak (3.0% → 2.0%) — worker confidence eroded         | 🟠 Softening                 |
| Initial Jobless Claims  | 211K — not yet flashing                                                  | 🟢 Benign                    |

> **Note:** Not every indicator is flashing red. The thesis is not that recession is certain — it is that U-3 alone gives an incomplete picture, and the indicators underneath show more stress than the headline suggests.

---

## Dashboard

Two Tableau Public dashboards built from this data:

**Dashboard 1 — Beyond U-3: Unemployment Measures**
- U-3 vs U-6 dual-axis line chart (1994–2026)
- Hidden unemployment gap (U-6 minus U-3) over time
- Labor Force Participation Rate (axis: 58–68)
- Employment-to-Population Ratio (axis: 50–68)

**Dashboard 2 — Leading Indicators**
- Temp Help Employment level with peak annotation (Mar 2022)
- Yield Curve (10Y–2Y) with inversion zone shading and recession markers
- Personal Saving Rate with pre-COVID average reference line (5.40%)
- Quits Rate with peak annotation (Nov 2021: 3.0%)

---

## Data Pipeline

```
FRED API (14 series)
      │
      ▼
python/fred_pipeline.py
  ├── fredapi library pulls all series
  ├── Resamples mixed-frequency data (daily/weekly/monthly → monthly)
  ├── Calculates derived fields (U3/U6 gap, temp help % decline from peak)
  └── Loads into PostgreSQL via SQLAlchemy
      │
      ▼
PostgreSQL 18 (labor_dashboard)
  ├── unemployment_measures
  ├── labor_force_participation
  ├── epop
  └── leading_indicators
      │
      ▼
CSV exports → Tableau Public (2 dashboards)
```

**Scheduling:** Windows Task Scheduler runs `fred_pipeline.py` on the 5th of each month, automatically refreshing all tables with the latest FRED releases.

---

## FRED Series Pulled

| FRED Series ID | Description                              | Table                       |
|----------------|------------------------------------------|-----------------------------|
| UNRATE         | U-3 Unemployment Rate                    | unemployment_measures       |
| U4RATE         | U-4 Unemployment Rate                    | unemployment_measures       |
| U5RATE         | U-5 Unemployment Rate                    | unemployment_measures       |
| U6RATE         | U-6 Unemployment Rate                    | unemployment_measures       |
| CIVPART        | Labor Force Participation Rate           | labor_force_participation   |
| EMRATIO        | Employment-to-Population Ratio           | epop                        |
| TEMPHELPS      | Temporary Help Services Employment       | leading_indicators          |
| JTSQUR         | JOLTS Quits Rate                         | leading_indicators          |
| PSAVERT        | Personal Saving Rate                     | leading_indicators          |
| ICSA           | Initial Jobless Claims (weekly → monthly)| leading_indicators          |
| T10Y2Y         | 10Y–2Y Treasury Spread (daily → monthly) | leading_indicators          |
| TOTALSL        | Total Consumer Credit Outstanding        | leading_indicators          |
| DRCCLACBS      | Credit Card Delinquency Rate             | leading_indicators          |
| LNS11300060    | Prime Age (25–54) LFPR                   | leading_indicators          |

---

## Key SQL Findings

```sql
-- U3/U6 gap by economic period
SELECT
    CASE
        WHEN date BETWEEN '2007-12-01' AND '2009-06-30' THEN 'Great Recession'
        WHEN date BETWEEN '2020-02-01' AND '2020-04-30' THEN 'COVID Shock'
        WHEN date BETWEEN '2001-03-01' AND '2001-11-30' THEN 'Dot-com Recession'
        ELSE 'Normal Period'
    END AS period,
    ROUND(AVG(u6_rate - u3_rate), 2) AS avg_gap_pts,
    COUNT(*) AS months
FROM unemployment_measures
GROUP BY 1
ORDER BY 2 DESC;

-- Result:
-- Great Recession  | 5.37 pts | 19 months
-- COVID Shock      | 5.33 pts |  3 months
-- Normal Period    | 4.42 pts | ~340 months
-- Dot-com          | 4.18 pts |  9 months
```

```sql
-- Pre-COVID baseline averages for reference lines
SELECT
    ROUND(AVG(quits_rate), 2)  AS avg_quits_pre_covid,   -- 1.91%
    ROUND(AVG(saving_rate), 2) AS avg_saving_pre_covid    -- 5.40%
FROM leading_indicators
WHERE date < '2020-01-01';
```

See [`sql/analysis_queries.sql`](sql/analysis_queries.sql) for the full set including window-function rolling averages and yield-curve inversion detection.

---

## Setup & Installation

### Prerequisites
- Python 3.x
- PostgreSQL 18
- FRED API key — [request one for free here](https://fred.stlouisfed.org/docs/api/api_key.html)

### Install dependencies
```bash
pip install fredapi pandas sqlalchemy psycopg2-binary python-dotenv
```

### Configure credentials
Copy `.env.example` to `.env` and fill in your own values. The pipeline reads credentials from environment variables — secrets never live in source.

```bash
cp .env.example .env
# then edit .env
```

### Create database tables
```bash
psql -U postgres -d labor_dashboard -f sql/schema.sql
```

### Run the pipeline
```bash
# load .env into the environment, then run
set -a; source .env; set +a
python python/fred_pipeline.py
```

Expected output:

```
Fetching core unemployment series...
  Core: 388 rows (1994-01-01 -> 2026-04-01)
Fetching leading indicators...
All tables updated successfully

-- Current Labor Market Snapshot ------------------
  U-3 Unemployment        4.3   (as of 2026-04-01)
  U-6 Unemployment        8.2   (as of 2026-04-01)
  U3-U6 Gap               3.9   (as of 2026-04-01)
  Temp Help Current       2485  (as of 2026-04-01)
  Temp Help Decline (%)   21.4  (as of 2026-04-01)
  Quits Rate              2.0   (as of 2026-03-01)
  Personal Saving Rate    3.6   (as of 2026-03-01)
  Yield Curve (10Y-2Y)    0.52  (as of 2026-04-01)
  Prime Age LFPR          83.8  (as of 2026-04-01)
```

---

## Repository Structure

```
labor-market-dashboard/
├── README.md
├── .env.example                     # template — copy to .env
├── .gitignore                       # ignores .env and friends
├── python/
│   └── fred_pipeline.py             # main pipeline, reads credentials from env
├── sql/
│   ├── schema.sql                   # CREATE TABLE statements
│   └── analysis_queries.sql         # key SQL findings + utilities
└── data/
    ├── master_export.csv            # core unemployment table, snapshot
    └── leading_indicators.csv       # leading indicators, snapshot
```

---

## Data Sources

All data via [FRED (Federal Reserve Bank of St. Louis)](https://fred.stlouisfed.org/). Series accessed and verified May 2026. Analysis informed by BLS Current Population Survey methodology and JOLTS documentation.

---

## Author

**Marks Guo**
Statistics & Finance, University of Rochester (GPA 3.70, graduating June 2027)
[Portfolio](https://marksguo.github.io/) · [GitHub](https://github.com/marksguo) · [Tableau](https://public.tableau.com/app/profile/guomarks)
