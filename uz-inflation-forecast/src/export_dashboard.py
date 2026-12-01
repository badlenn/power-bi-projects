"""Export project results as JSON files ({rows, meta}) for the dashboard.

Each file carries the code that produced it (read from disk) in `meta`,
so every number on the dashboard can be traced back.
Usage:  python src/export_dashboard.py   -> results/dashboard/*.json
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
OUT = ROOT / "results" / "dashboard"
PRESS_URL = "https://cbu.uz/ru/monetary-policy/publications/press-releases/{}/"
MODEL_NAMES = {"naive": "Наивный", "seasonal_level": "Сезонная", "sarima": "SARIMA", "ridge": "Ridge",
               "lightgbm": "LightGBM", "combo": "Итоговая (комбинация)",
               "exp_households": "Ожидания населения", "exp_business": "Ожидания бизнеса"}


def code(name: str) -> dict:
    return {"label": name, "value": (SRC / name).read_text(encoding="utf-8"), "type": "code", "lang": "python"}


def clean(value):
    if isinstance(value, float):
        return None if math.isnan(value) else round(value, 4)
    return value


def rows_of(df: pd.DataFrame) -> list[dict]:
    return [{k: clean(v) for k, v in rec.items()} for rec in df.to_dict(orient="records")]


def write(name: str, rows: list[dict], meta: list[dict]) -> None:
    path = OUT / f"{name}.json"
    path.write_text(json.dumps({"rows": rows, "meta": meta}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{path.relative_to(ROOT)}: {len(rows)} rows, {path.stat().st_size // 1024} KB")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)

    monthly = pd.read_csv(ROOT / "data/processed/monthly.csv")
    cols = ["date", "cpi_yoy", "cpi_mom", "core_yoy", "exp_households", "exp_business", "policy_rate", "usd_uzs"]
    write("monthly", rows_of(monthly[cols]), [
        code("build_dataset.py"),
        {"label": "Источник", "value": "cbu.uz: Excel-файлы «Годовая и месячная инфляция», «Инфляционные ожидания», "
                                       "«Основная ставка»; официальные курсы из JSON-API ЦБ (раз в неделю, среднее за месяц)"},
        {"label": "Загрузка", "value": "src/fetch_data.py, 1 декабря 2026"},
    ])

    vs = pd.read_csv(ROOT / "results/vs_cbu.csv")
    fc_src = pd.read_csv(ROOT / "data/cbu_forecasts.csv")
    vs["target_year"] = vs["target"].str[-4:].astype(int)
    vs = vs.merge(fc_src[["meeting_date", "target_year", "release_id", "quote_ru"]],
                  on=["meeting_date", "target_year"], how="left")
    vs["release_url"] = vs["release_id"].map(lambda i: PRESS_URL.format(int(i)))
    vs = vs.rename(columns={"h": "horizon_months", "combo": "model"})
    keep = ["meeting_date", "target_year", "horizon_months", "cbu_point", "cbu_low", "cbu_high",
            "model", "naive", "actual", "quote_ru", "release_url"]
    write("cbu_vs_model", rows_of(vs[keep]), [
        code("backtest.py"), code("models.py"),
        {"label": "Вход", "value": "data/cbu_forecasts.csv (прогнозы ЦБ из пресс-релизов, с цитатами), data/processed/monthly.csv"},
        {"label": "Правило", "value": "Модель видит данные строго до даты заседания: при заседании до 10-го числа ИПЦ прошлого месяца считается неопубликованным"},
    ])

    m = pd.read_csv(ROOT / "results/metrics.csv")
    m["model_name"] = m["model"].map(MODEL_NAMES)
    m = m.rename(columns={"dm_pvalue_vs_naive": "dm_pvalue"})
    write("accuracy", rows_of(m[["h", "model", "model_name", "n", "rmse", "mae", "bias", "rmse_vs_naive", "dm_pvalue"]]), [
        code("backtest.py"), code("models.py"),
        {"label": "Вход", "value": "data/processed/monthly.csv; прогнозы с каждого месяца 2021-01 … 2026-09, расширяющееся окно"},
    ])

    live = pd.read_csv(ROOT / "results/live_forecast.csv")
    write("forecast", rows_of(live[["origin", "target_month", "h", "forecast", "lo80", "hi80"]]), [
        code("backtest.py"), code("models.py"),
        {"label": "Вход", "value": "data/processed/monthly.csv; модель «Итоговая (комбинация)», интервал из квантилей 10% и 90% ошибок на истории"},
    ])


if __name__ == "__main__":
    main()
