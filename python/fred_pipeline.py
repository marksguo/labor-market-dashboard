"""
fred_pipeline.py
================
Automated FRED -> PostgreSQL pipeline for the Beyond U-3 labor market dashboard.

Pulls 14 economic series from FRED, resamples mixed-frequency data to monthly,
computes derived metrics (U-3/U-6 gap, temp help % off all-time peak), and
loads the result into a normalized PostgreSQL schema.

Scheduled via Windows Task Scheduler on the 5th of each month, following
the typical BLS Employment Situation release window.

Configuration is read from environment variables. Copy .env.example to .env
and fill in your own credentials, then `set -a; source .env; set +a` (Bash)
or use `python-dotenv`.
"""

import os
import sys

import pandas as pd
from fredapi import Fred
from sqlalchemy import create_engine, text


# ── Configuration ──────────────────────────────────────────
FRED_API_KEY = os.environ.get("FRED_API_KEY")
DB_USER      = os.environ.get("DB_USER", "postgres")
DB_PASSWORD  = os.environ.get("DB_PASSWORD")
DB_HOST      = os.environ.get("DB_HOST", "localhost")
DB_PORT      = os.environ.get("DB_PORT", "5432")
DB_NAME      = os.environ.get("DB_NAME", "labor_dashboard")

if not FRED_API_KEY:
    sys.exit("ERROR: FRED_API_KEY is not set. Get one at https://fred.stlouisfed.org/docs/api/api_key.html")
if not DB_PASSWORD:
    sys.exit("ERROR: DB_PASSWORD is not set. Copy .env.example to .env and fill it in.")


# ── Series definitions ─────────────────────────────────────
CORE_SERIES = {
    "u3_rate":    "UNRATE",      # U-3 Unemployment Rate
    "u4_rate":    "U4RATE",      # U-4 (+ discouraged workers)
    "u5_rate":    "U5RATE",      # U-5 (+ marginally attached)
    "u6_rate":    "U6RATE",      # U-6 (+ involuntary part-time)
    "lfpr":       "CIVPART",     # Labor Force Participation Rate
    "epop_ratio": "EMRATIO",     # Employment-to-Population Ratio
}

INDICATOR_SERIES = {
    "temp_help":       "TEMPHELPS",    # Temporary Help Services Employment
    "quits_rate":      "JTSQUR",       # JOLTS Quits Rate
    "saving_rate":     "PSAVERT",      # Personal Saving Rate
    "jobless_claims":  "ICSA",         # Initial Jobless Claims (weekly)
    "yield_curve":     "T10Y2Y",       # 10Y-2Y Treasury Spread (daily)
    "consumer_credit": "TOTALSL",      # Total Consumer Credit Outstanding
    "cc_delinquency":  "DRCCLACBS",    # Credit Card Delinquency Rate
    "prime_age_lfpr":  "LNS11300060",  # Prime Age (25-54) LFPR
}


# ── Connect ────────────────────────────────────────────────
fred = Fred(api_key=FRED_API_KEY)
engine = create_engine(
    f"postgresql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"
)


# ── Fetch core series ──────────────────────────────────────
print("Fetching core unemployment series...")
core_frames = {col: fred.get_series(series_id) for col, series_id in CORE_SERIES.items()}

core_df = pd.DataFrame(core_frames)
core_df.index.name = "date"
core_df = core_df.reset_index()
core_df["date"] = pd.to_datetime(core_df["date"])
core_df = core_df[core_df["u6_rate"].notna()].copy()
core_df["u3_u6_gap"] = (core_df["u6_rate"] - core_df["u3_rate"]).round(2)
print(f"  Core: {len(core_df)} rows ({core_df['date'].min().date()} -> {core_df['date'].max().date()})")


# ── Fetch leading indicators ───────────────────────────────
print("Fetching leading indicators...")
ind_frames = {}
for col, series_id in INDICATOR_SERIES.items():
    print(f"  Pulling {series_id}...")
    ind_frames[col] = fred.get_series(series_id)

ind_df = pd.DataFrame(ind_frames)
ind_df.index.name = "date"
ind_df = ind_df.reset_index()
ind_df["date"] = pd.to_datetime(ind_df["date"])

# Resample weekly/daily series to month-start frequency
ind_df = ind_df.set_index("date").resample("MS").mean().reset_index()
ind_df = ind_df[ind_df["date"] >= "1994-01-01"].copy()

# Dynamically compute temp-help peak each run so the metric stays correct
temp_help_peak = ind_df["temp_help"].max()
temp_help_peak_date = ind_df.loc[ind_df["temp_help"].idxmax(), "date"].date()
ind_df["temp_help_pct_decline"] = (
    (temp_help_peak - ind_df["temp_help"]) / temp_help_peak * 100
).round(1)

print(f"  Indicators: {len(ind_df)} rows")


# ── Load into PostgreSQL ───────────────────────────────────
print("Loading into PostgreSQL...")
with engine.begin() as conn:
    conn.execute(text("DELETE FROM unemployment_measures"))
    conn.execute(text("DELETE FROM labor_force_participation"))
    conn.execute(text("DELETE FROM epop"))
    conn.execute(text("DELETE FROM leading_indicators"))

    core_df[["date", "u3_rate", "u4_rate", "u5_rate", "u6_rate"]].to_sql(
        "unemployment_measures", conn, if_exists="append", index=False, method="multi"
    )
    core_df[["date", "lfpr"]].to_sql(
        "labor_force_participation", conn, if_exists="append", index=False, method="multi"
    )
    core_df[["date", "epop_ratio"]].to_sql(
        "epop", conn, if_exists="append", index=False, method="multi"
    )

    ind_cols = [
        "date", "temp_help", "temp_help_pct_decline", "quits_rate",
        "saving_rate", "jobless_claims", "yield_curve",
        "consumer_credit", "cc_delinquency", "prime_age_lfpr",
    ]
    ind_df[ind_cols].to_sql(
        "leading_indicators", conn, if_exists="append", index=False, method="multi"
    )

print("All tables updated successfully")
print(f"  Core rows:      {len(core_df)}")
print(f"  Indicator rows: {len(ind_df)}")


# ── Snapshot ───────────────────────────────────────────────
def get_latest(df, col):
    """Return (value, date) of most recent non-null entry for a column."""
    valid = df[["date", col]].dropna()
    if valid.empty:
        return None, None
    row = valid.iloc[-1]
    return row[col], row["date"].date()


print("\n-- Current Labor Market Snapshot ------------------")
for label, val, date in [
    ("U-3 Unemployment",      *get_latest(core_df, "u3_rate")),
    ("U-6 Unemployment",      *get_latest(core_df, "u6_rate")),
    ("U3-U6 Gap",             *get_latest(core_df, "u3_u6_gap")),
    ("Temp Help Current",     *get_latest(ind_df,  "temp_help")),
    ("Temp Help Decline (%)", *get_latest(ind_df,  "temp_help_pct_decline")),
    ("Quits Rate",            *get_latest(ind_df,  "quits_rate")),
    ("Personal Saving Rate",  *get_latest(ind_df,  "saving_rate")),
    ("Yield Curve (10Y-2Y)",  *get_latest(ind_df,  "yield_curve")),
    ("Prime Age LFPR",        *get_latest(ind_df,  "prime_age_lfpr")),
]:
    print(f"  {label:<22}  {val}  (as of {date})")

print(f"\n  Temp Help All-Time Peak: {temp_help_peak:,.1f}K on {temp_help_peak_date}")
