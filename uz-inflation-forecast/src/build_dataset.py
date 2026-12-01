"""Turn raw CBU files into one tidy monthly table: data/processed/monthly.csv.

Usage:  python src/build_dataset.py
"""
from __future__ import annotations

import re
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "processed" / "monthly.csv"

# Uzbek (Latin) month names as used by cbu.uz; "iyun"/"iyul" need 4 letters
UZ_MONTHS = {"yan": 1, "fev": 2, "mar": 3, "apr": 4, "may": 5, "iyun": 6,
             "iyul": 7, "avg": 8, "sen": 9, "okt": 10, "noy": 11, "dek": 12}


def uz_month(label) -> pd.Timestamp | None:
    """'Sentyabr 2026' -> 2026-09-01; anything else -> None."""
    if not isinstance(label, str):
        return None
    m = re.match(r"\s*([A-Za-z‘'’`]+)\s+(\d{4})", label)
    if not m:
        return None
    name = m.group(1).lower()
    month = UZ_MONTHS.get(name[:4]) or UZ_MONTHS.get(name[:3])
    return pd.Timestamp(int(m.group(2)), month, 1) if month else None


def read_month_table(file: str, columns: list[str]) -> pd.DataFrame:
    raw = pd.read_excel(RAW / file, sheet_name=0, header=None)
    raw["date"] = raw[0].map(uz_month)
    df = raw.dropna(subset=["date"]).set_index("date").iloc[:, 1:1 + len(columns)]
    df.columns = columns
    return df.apply(pd.to_numeric, errors="coerce")


def policy_rate_monthly(index: pd.DatetimeIndex) -> pd.Series:
    """Policy rate in force on the last day of each month."""
    raw = pd.read_excel(RAW / "policy_rate.xlsx", sheet_name="policy rate")
    starts = raw.iloc[:, 0].astype(str).str.extract(r"(\d{2}\.\d{2}\.\d{4})")[0]
    steps = pd.Series(raw.iloc[:, 1].astype(float).values,
                      index=pd.to_datetime(starts, format="%d.%m.%Y")).sort_index()
    month_end = index + pd.offsets.MonthEnd(0)
    return pd.Series(steps.reindex(month_end, method="ffill").values, index=index)


def fx_monthly() -> pd.DataFrame:
    fx = pd.read_csv(RAW / "fx_weekly.csv", parse_dates=["request_date"])
    fx["date"] = fx["request_date"].dt.to_period("M").dt.to_timestamp()
    wide = fx.pivot_table(index="date", columns="ccy", values="uzs_per_unit", aggfunc="mean")
    return wide[["USD", "RUB"]].rename(columns=lambda c: f"{c.lower()}_uzs")


def build() -> pd.DataFrame:
    cpi = read_month_table("cpi_headline_core.xlsx",
                           ["cpi_mom", "cpi_yoy", "core_mom", "core_yoy"])
    alt = read_month_table("cpi_core_measures.xlsx",
                           ["_core_mom", "trimmed_mom", "median_mom",
                            "_core_yoy", "trimmed_yoy", "median_yoy"])
    exp = read_month_table("inflation_expectations.xlsx", ["exp_households", "exp_business"])

    df = cpi.join(alt.drop(columns=["_core_mom", "_core_yoy"]), how="left")
    df = df.join(exp, how="left").join(fx_monthly(), how="left")
    df["policy_rate"] = policy_rate_monthly(df.index)

    # FX depreciation of the sum, % (positive = sum weaker)
    for ccy in ("usd", "rub"):
        df[f"{ccy}_yoy"] = df[f"{ccy}_uzs"].pct_change(12, fill_method=None) * 100
        df[f"{ccy}_mom"] = df[f"{ccy}_uzs"].pct_change(1, fill_method=None) * 100
    df["real_rate_ex_ante"] = df["policy_rate"] - df["exp_households"]

    df.index.name = "date"
    return df.round(4)


if __name__ == "__main__":
    data = build()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    data.to_csv(OUT)
    print(f"saved {OUT.relative_to(ROOT)}: {data.index.min():%Y-%m} .. {data.index.max():%Y-%m}, {len(data)} rows")
    print(data.notna().sum().to_string())
