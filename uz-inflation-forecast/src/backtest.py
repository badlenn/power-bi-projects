"""Pseudo-out-of-sample evaluation, comparison with CBU forecasts, live forecast.

For every forecast origin t the models see only data up to t (expanding
window), forecast y/y CPI inflation at t+h, and the error is measured once
the actual value is known.

Usage:  python src/backtest.py
Outputs: results/*.csv
"""
from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

from models import EXPECTATION_BENCHMARKS, MODELS, add_features

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "results"
EVAL_START = pd.Timestamp("2021-01-01")
HORIZONS = range(1, 13)
REPORT_HORIZONS = (1, 3, 6, 12)


def load() -> pd.DataFrame:
    df = pd.read_csv(ROOT / "data" / "processed" / "monthly.csv", index_col="date", parse_dates=True)
    return add_features(df)


def _run_horizon(h: int) -> list[dict]:
    df = load()
    last = df.index[-1]
    origins = df.loc[EVAL_START:last - pd.DateOffset(months=h)].index
    rows = []
    for origin in origins:
        actual = df.at[origin + pd.DateOffset(months=h), "cpi_yoy"]
        models = dict(MODELS)
        if h == 12:
            models |= EXPECTATION_BENCHMARKS
        for name, fn in models.items():
            rows.append({"origin": origin.date(), "h": h, "model": name,
                         "forecast": fn(df, origin, h), "actual": actual})
    return rows


def diebold_mariano(e_model: np.ndarray, e_bench: np.ndarray, h: int) -> float:
    """Two-sided p-value, squared loss, HAC variance, Harvey-Leybourne-Newbold correction."""
    d = e_model ** 2 - e_bench ** 2
    n = len(d)
    dc = d - d.mean()
    gamma = [np.sum(dc[k:] * dc[:n - k]) / n for k in range(h)]
    var = (gamma[0] + 2 * sum(gamma[1:])) / n
    if var <= 0:
        var = gamma[0] / n
    stat = d.mean() / np.sqrt(var)
    stat *= np.sqrt((n + 1 - 2 * h + h * (h - 1) / n) / n)
    return float(2 * stats.t.sf(abs(stat), df=n - 1))


def metrics(fc: pd.DataFrame) -> pd.DataFrame:
    fc = fc.dropna(subset=["forecast"]).assign(error=lambda x: x.forecast - x.actual)
    out = []
    for (h, model), g in fc.groupby(["h", "model"]):
        base = fc[(fc.h == h) & (fc.model == "naive")].set_index("origin")["error"]
        e = g.set_index("origin")["error"]
        common = e.index.intersection(base.index)
        rmse = np.sqrt(np.mean(e ** 2))
        rmse_naive_common = np.sqrt(np.mean(base[common] ** 2))
        out.append({
            "h": h, "model": model, "n": len(e),
            "rmse": rmse, "mae": e.abs().mean(), "bias": e.mean(),
            "rmse_vs_naive": np.sqrt(np.mean(e[common] ** 2)) / rmse_naive_common,
            "dm_pvalue_vs_naive": np.nan if model == "naive"
            else diebold_mariano(e[common].to_numpy(), base[common].to_numpy(), h),
        })
    return pd.DataFrame(out).round(3)


def origin_for_meeting(meeting: pd.Timestamp) -> pd.Timestamp:
    """Last month of CPI the model may use for a CBU meeting.

    Conservative (in CBU's favour): CPI for month m-1 is assumed known only for
    meetings on or after the 10th; early-month meetings get data up to m-2.
    """
    lag = 1 if meeting.day >= 10 else 2
    return (meeting - pd.DateOffset(months=lag)).to_period("M").to_timestamp()


def vs_cbu(df: pd.DataFrame) -> pd.DataFrame:
    cbu = pd.read_csv(ROOT / "data" / "cbu_forecasts.csv", parse_dates=["meeting_date"])
    rows = []
    for r in cbu.itertuples():
        target = pd.Timestamp(r.target_year, 12, 1)
        origin = origin_for_meeting(r.meeting_date)
        h = (target.year - origin.year) * 12 + target.month - origin.month
        actual = df.at[target, "cpi_yoy"] if target in df.index else np.nan
        row = {"meeting_date": r.meeting_date.date(), "target": f"Dec {r.target_year}",
               "origin": origin.date(), "h": h, "cbu_point": r.point,
               "cbu_low": r.low, "cbu_high": r.high, "actual": actual}
        for name in ("naive", "seasonal_level", "sarima", "ridge", "combo"):
            row[name] = MODELS[name](live_frame(df, origin), origin, h)
        rows.append(row)
    return pd.DataFrame(rows).round(2)


def live_frame(df: pd.DataFrame, origin: pd.Timestamp) -> pd.DataFrame:
    """Data as of `origin`; survey expectations are published with a lag, so
    the last survey value is carried forward to the origin if missing."""
    out = df.loc[:origin].copy()
    exp_cols = [c for c in out.columns if c.startswith("exp_")]
    out[exp_cols] = out[exp_cols].ffill()
    return out


def live_forecast(df: pd.DataFrame, fc: pd.DataFrame, model: str = "combo") -> pd.DataFrame:
    origin = df.index[-1]
    frame = live_frame(df, origin)
    err = fc[fc.model == model].assign(error=lambda x: x.actual - x.forecast)
    rows = []
    for h in HORIZONS:
        point = MODELS[model](frame, origin, h)
        e = err[err.h == h]["error"]
        rows.append({"origin": origin.date(), "h": h,
                     "target_month": (origin + pd.DateOffset(months=h)).date(),
                     "forecast": point,
                     "lo80": point + e.quantile(0.10), "hi80": point + e.quantile(0.90)})
    return pd.DataFrame(rows).round(2)


def main() -> None:
    RES.mkdir(exist_ok=True)
    with ProcessPoolExecutor() as pool:
        fc = pd.DataFrame([row for rows in pool.map(_run_horizon, HORIZONS) for row in rows])
    fc.round(3).to_csv(RES / "backtest_forecasts.csv", index=False)

    m = metrics(fc)
    m.to_csv(RES / "metrics.csv", index=False)
    print(m[m.h.isin(REPORT_HORIZONS)].to_string(index=False))

    df = load()
    v = vs_cbu(df)
    v.to_csv(RES / "vs_cbu.csv", index=False)
    print("\n", v.to_string(index=False))

    live = live_forecast(df, fc)
    live.to_csv(RES / "live_forecast.csv", index=False)
    print("\n", live.to_string(index=False))


if __name__ == "__main__":
    main()
