"""Charts for the README / portfolio page.  Usage:  python src/figures.py"""
from __future__ import annotations

from pathlib import Path

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "results"
FIG = RES / "figures"

# validated categorical slots (fixed order) + chart chrome
BLUE, ORANGE, AQUA, VIOLET = "#257de0", "#f47230", "#00b894", "#6a4ce2"
INK, INK2, GRID, AXIS, NEUTRAL = "#191919", "#666666", "#e7e7e7", "#c2c2c2", "#8c8c8c"

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 10, "text.color": INK,
    "axes.edgecolor": AXIS, "axes.labelcolor": INK2, "axes.grid": True,
    "grid.color": GRID, "grid.linewidth": 0.6, "axes.spines.top": False,
    "axes.spines.right": False, "axes.spines.left": False,
    "xtick.color": INK2, "ytick.color": INK2, "lines.linewidth": 2,
    "legend.frameon": False, "figure.dpi": 100, "savefig.dpi": 200,
    "savefig.bbox": "tight", "figure.facecolor": "white", "axes.facecolor": "white",
})

LABELS = {"naive": "Наивный (без изменений)", "seasonal_level": "Сезонная модель",
          "sarima": "SARIMA", "ridge": "Ridge-регрессия", "lightgbm": "LightGBM",
          "combo": "Комбинация (итоговая)"}


def title(ax, main: str, sub: str) -> None:
    ax.set_title(main, loc="left", fontsize=13, fontweight="bold", color=INK, pad=24)
    ax.text(0, 1.02, sub, transform=ax.transAxes, fontsize=9.5, color=INK2, va="bottom")


def end_label(ax, x, y, text, color, dy: float = 0) -> None:
    ax.annotate(text, (x, y), xytext=(6, dy), textcoords="offset points",
                va="center", fontsize=9, color=INK)
    ax.plot([x], [y], "o", ms=5, color=color, mec="white", mew=1.5, zorder=5)


def fig_expectations(df: pd.DataFrame) -> None:
    d = df.loc["2018":]
    fig, ax = plt.subplots(figsize=(9, 4.6))
    series = [("cpi_yoy", "Фактическая инфляция", BLUE, 0),
              ("exp_households", "Ожидания населения", ORANGE, 6),
              ("exp_business", "Ожидания бизнеса", AQUA, -6)]
    for col, name, color, dy in series:
        s = d[col].dropna()
        ax.plot(s.index, s, color=color, label=name)
        end_label(ax, s.index[-1], s.iloc[-1], f"{s.iloc[-1]:.1f}%", color, dy)
    ax.axhline(5, color=NEUTRAL, lw=1.2, ls=(0, (4, 3)))
    ax.text(d.index[0], 5.3, "Цель ЦБ 5%", fontsize=9, color=INK2)
    ax.set_ylim(0, 22)
    ax.yaxis.set_major_locator(plt.MultipleLocator(5))
    ax.yaxis.set_major_formatter(lambda v, _: f"{v:.0f}%")
    ax.legend(loc="upper right", ncols=3, fontsize=9)
    title(ax, "Инфляция в Узбекистане и инфляционные ожидания",
          "Годовой рост цен и ожидания на 12 месяцев вперёд, опросы ЦБУ")
    fig.savefig(FIG / "01_inflation_expectations.png")
    plt.close(fig)


def fig_accuracy(metrics: pd.DataFrame, models: list[str]) -> None:
    fig, ax = plt.subplots(figsize=(9, 4.6))
    colors = [NEUTRAL, BLUE, ORANGE, AQUA, VIOLET]
    for model, color in zip(models, colors):
        m = metrics[metrics.model == model].sort_values("h")
        ls = (0, (4, 3)) if model == "naive" else "-"
        ax.plot(m.h, m.rmse, color=color, ls=ls, label=LABELS[model])
        end_label(ax, m.h.iloc[-1], m.rmse.iloc[-1], f"{m.rmse.iloc[-1]:.2f}", color)
    ax.set_xticks(range(1, 13))
    ax.set_xlabel("Горизонт прогноза, месяцев")
    ax.set_ylim(bottom=0)
    ax.yaxis.set_major_formatter(lambda v, _: f"{v:.1f} п.п.")
    ax.legend(loc="upper left", fontsize=9)
    title(ax, "На 1–6 месяцев модель точнее наивного прогноза, на год — нет",
          "RMSE прогноза годовой инфляции, проверка на 2021–2026 (только прошлые данные на момент прогноза)")
    fig.savefig(FIG / "02_accuracy_by_horizon.png")
    plt.close(fig)


def fig_vs_cbu(v: pd.DataFrame, model: str) -> None:
    v = v.dropna(subset=["actual"]).copy()
    v["meeting_date"] = pd.to_datetime(v["meeting_date"])
    targets = list(dict.fromkeys(v["target"]))
    fig, axes = plt.subplots(1, len(targets), figsize=(10, 4.4), sharey=True)
    for ax, target in zip(axes, targets):
        g = v[v.target == target]
        ax.axhline(g.actual.iloc[0], color=INK, lw=1.2)
        ax.vlines(g.meeting_date, g.cbu_low, g.cbu_high, color=ORANGE, lw=2, alpha=0.45)
        ax.plot(g.meeting_date, g.cbu_point, "o", color=ORANGE, ms=7, mec="white", mew=1.5, label="Прогноз ЦБ")
        ax.plot(g.meeting_date, g[model], "D", color=BLUE, ms=6.5, mec="white", mew=1.5, label="Моя модель")
        ax.set_title(f"{target.replace('Dec', 'Декабрь')}: факт {g.actual.iloc[0]:.1f}%", fontsize=10.5, color=INK, loc="left")
        ax.xaxis.set_major_locator(mdates.MonthLocator(bymonth=[1, 4, 7, 10]))
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%m.%y"))
        ax.tick_params(axis="x", labelsize=8.5)
    axes[0].yaxis.set_major_formatter(lambda v_, _: f"{v_:.0f}%")
    axes[0].legend(loc="lower left", fontsize=9)
    err = v[["cbu_point", model]].sub(v.actual, axis=0).abs().mean()
    fig.suptitle(f"ЦБ прогнозирует точнее: средняя ошибка {err.cbu_point:.1f} п.п. против {err[model]:.1f} у модели",
                 x=0.06, ha="left",
                 fontsize=13, fontweight="bold", color=INK)
    fig.text(0.06, 0.905, "Каждая точка — прогноз, сделанный к дате заседания ЦБ; линия — фактическая инфляция в декабре",
             fontsize=9.5, color=INK2)
    fig.subplots_adjust(top=0.8, wspace=0.08)
    fig.savefig(FIG / "03_vs_cbu.png")
    plt.close(fig)


def fig_live(df: pd.DataFrame, live: pd.DataFrame, cbu_year_end: float | None) -> None:
    hist = df["cpi_yoy"].loc["2024-07":]
    live = live.assign(target_month=pd.to_datetime(live.target_month))
    fig, ax = plt.subplots(figsize=(9, 4.6))
    ax.plot(hist.index, hist, color=INK, lw=2, label="Факт")
    path_x = [hist.index[-1], *live.target_month]
    ax.fill_between(live.target_month, live.lo80, live.hi80, color=BLUE, alpha=0.15, lw=0,
                    label="80% интервал (по ошибкам на истории)")
    ax.plot(path_x, [hist.iloc[-1], *live.forecast], color=BLUE, ls=(0, (4, 2)), label="Прогноз модели")
    end_label(ax, live.target_month.iloc[-1], live.forecast.iloc[-1], f"{live.forecast.iloc[-1]:.1f}%", BLUE)
    dec = live[live.target_month.dt.month == 12].iloc[0]
    ax.plot([dec.target_month], [dec.forecast], "o", color=BLUE, ms=7, mec="white", mew=1.5)
    ax.annotate(f"дек: модель {dec.forecast:.1f}%", (dec.target_month, dec.forecast),
                xytext=(0, -26), textcoords="offset points", ha="center", fontsize=9, color=INK)
    if cbu_year_end is not None:
        ax.plot([dec.target_month], [cbu_year_end], "o", color=ORANGE, ms=7, mec="white", mew=1.5,
                label="Прогноз ЦБ на конец года")
        ax.annotate(f"ЦБ ≈{cbu_year_end:.0f}%", (dec.target_month, cbu_year_end),
                    xytext=(0, 12), textcoords="offset points", ha="center", fontsize=9, color=INK)
    ax.axhline(5, color=NEUTRAL, lw=1.2, ls=(0, (4, 3)))
    ax.text(hist.index[0], 5.15, "Цель ЦБ 5%", fontsize=9, color=INK2)
    ax.yaxis.set_major_formatter(lambda v, _: f"{v:.0f}%")
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%m.%Y"))
    ax.legend(loc="upper right", fontsize=9)
    title(ax, f"Прогноз инфляции на 12 месяцев от {hist.index[-1]:%m.%Y}",
          "Годовая инфляция, %; модель «комбинация»; интервал — по ошибкам модели на 2021–2026")
    fig.savefig(FIG / "04_live_forecast.png")
    plt.close(fig)


def main() -> None:
    FIG.mkdir(parents=True, exist_ok=True)
    df = pd.read_csv(ROOT / "data" / "processed" / "monthly.csv", index_col="date", parse_dates=True)
    metrics = pd.read_csv(RES / "metrics.csv")
    v = pd.read_csv(RES / "vs_cbu.csv")
    live = pd.read_csv(RES / "live_forecast.csv")
    origin_year = pd.to_datetime(live.origin.iloc[0]).year
    cbu = v[v.target == f"Dec {origin_year}"]
    fig_expectations(df)
    fig_accuracy(metrics, ["naive", "combo", "ridge", "lightgbm"])
    fig_vs_cbu(v, "combo")
    fig_live(df, live, float(cbu.cbu_point.iloc[-1]) if len(cbu) else None)
    print("figures saved to", FIG.relative_to(ROOT))


if __name__ == "__main__":
    main()
