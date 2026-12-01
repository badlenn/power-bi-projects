"""Fill the portfolio page template with the latest results of uz-inflation-forecast.

Usage:  python portfolio/build_inflation_page.py
Writes portfolio/inflation-uz.html. Headline numbers in the page text are
written by hand; re-check them after a rerun of the backtest.
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
PROJ = HERE.parent / "uz-inflation-forecast"


def r(x):
    return None if pd.isna(x) else round(float(x), 2)


def page_data() -> dict:
    d = pd.read_csv(PROJ / "data/processed/monthly.csv", index_col=0, parse_dates=True)
    m = pd.read_csv(PROJ / "results/metrics.csv")
    v = pd.read_csv(PROJ / "results/vs_cbu.csv").dropna(subset=["actual"])
    live = pd.read_csv(PROJ / "results/live_forecast.csv")
    return {
        "infl": [[i.strftime("%Y-%m"), r(x.cpi_yoy), r(x.exp_households), r(x.exp_business)]
                 for i, x in d.loc["2018":].iterrows()],
        "acc": {k: [r(x) for x in m[m.model == k].sort_values("h").rmse]
                for k in ["naive", "combo", "ridge", "lightgbm", "sarima", "seasonal_level"]},
        "cbu": [[x.meeting_date, x.target[-4:], int(x.h), r(x.cbu_point), r(x.cbu_low), r(x.cbu_high),
                 r(x.combo), r(x.naive), r(x.actual)] for x in v.itertuples()],
        "live": [[x.target_month[:7], r(x.forecast), r(x.lo80), r(x.hi80)] for x in live.itertuples()],
    }


if __name__ == "__main__":
    template = (HERE / "inflation-uz.template.html").read_text(encoding="utf-8")
    data = json.dumps(page_data(), ensure_ascii=False, separators=(",", ":"))
    out = HERE / "inflation-uz.html"
    out.write_text(template.replace("__DATA__", data), encoding="utf-8")
    print(f"saved {out.relative_to(HERE.parent)} ({out.stat().st_size // 1024} KB)")
