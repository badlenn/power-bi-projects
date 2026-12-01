"""Build analysis tables: rate decisions with a tone index, monthly and daily rates.

Usage:  python src/build_data.py
Outputs: data/processed/{decisions,monthly,uzonia_daily}.csv
"""
from __future__ import annotations

import csv
import re
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "processed"

RU_MONTHS = {"январ": 1, "феврал": 2, "март": 3, "апрел": 4, "ма": 5, "июн": 6, "июл": 7, "август": 8,
             "сентябр": 9, "октябр": 10, "ноябр": 11, "декабр": 12}
MONTH_NAMES = ["январь", "февраль", "март", "апрель", "май", "июнь", "июль", "август", "сентябрь", "октябрь", "ноябрь", "декабрь"]

# Tone lexicon, fixed before looking at how tone relates to decisions.
# Stems are matched in lower-case text with "ё" replaced by "е".
# Sentences that state the decision itself ("...основную ставку...") are excluded,
# so the index measures the language about inflation and risks, not the decision.
HAWKISH = [r"ужесточ", r"жестк", r"проинфляц", r"повышательн", r"инфляционн\w* давлен", r"давлени\w* на цен",
           r"ускорени\w* инфляц", r"инфляци\w* ускорил", r"перегрев", r"высок\w* (?:совокупн\w* )?спрос",
           r"усилени\w* (?:инфляц|риск)", r"риск\w* (?:сохраня|усилива|возраста)", r"рост\w* цен"]
DOVISH = [r"смягч", r"ослаблени\w* (?:инфляц|давлен)", r"замедлени\w* инфляц", r"инфляци\w* замедлил",
          r"дезинфляц", r"понижательн", r"инфляци\w* снизил", r"снижени\w* инфляционн\w* ожидани",
          r"умеренн\w* (?:рост|инфляц)", r"стабилизаци\w* (?:цен|инфляц)", r"снижени\w* давлени"]


def month_no(word: str) -> int | None:
    word = word.lower()
    for stem in sorted(RU_MONTHS, key=len, reverse=True):
        if word.startswith(stem):
            return RU_MONTHS[stem]
    return None


def title_date(title: str) -> pd.Timestamp | None:
    m = re.search(r"(\d{1,2})\s+([а-яё]+)\s+(20\d\d)", title.lower())
    if m and (mo := month_no(m.group(2))):
        return pd.Timestamp(int(m.group(3)), mo, int(m.group(1)))
    return None


def tone(text: str) -> dict:
    text = text.lower().replace("ё", "е")
    sentences = [s for s in re.split(r"(?<=[.!?])\s+|\n", text) if s and not re.search(r"основн\w* ставк", s)]
    body = " ".join(sentences)
    hawk = sum(len(re.findall(p, body)) for p in HAWKISH)
    dove = sum(len(re.findall(p, body)) for p in DOVISH)
    words = len(re.findall(r"\w+", body))
    return {"words": words, "hawkish": hawk, "dovish": dove,
            "tone": (hawk - dove) / (hawk + dove) if hawk + dove else 0.0}


def policy_rate_steps() -> pd.Series:
    raw = pd.read_excel(RAW / "policy_rate.xlsx", sheet_name="policy rate")
    starts = raw.iloc[:, 0].astype(str).str.extract(r"(\d{2}\.\d{2}\.\d{4})")[0]
    return pd.Series(raw.iloc[:, 1].astype(float).values, index=pd.to_datetime(starts, format="%d.%m.%Y")).sort_index()


def rate_on(steps: pd.Series, day: pd.Timestamp) -> float:
    return float(steps[steps.index <= day].iloc[-1])


def build_decisions(steps: pd.Series) -> pd.DataFrame:
    rows = []
    for r in csv.DictReader((RAW / "press_index.csv").open(encoding="utf-8")):
        if re.search(r"о переносе", r["title"], re.I):
            continue
        text = (RAW / "press" / f"{r['id']}.txt").read_text(encoding="utf-8").split("\n\n", 1)[1]
        if len(text) < 1000:  # short news items that repeat a full release
            continue
        date = title_date(r["title"]) or (pd.Timestamp(r["published"]) if r["published"] else None)
        if date is None or date < pd.Timestamp("2020-01-01"):
            continue
        before = rate_on(steps, date - pd.Timedelta(days=1))
        after = rate_on(steps, date + pd.Timedelta(days=10))  # new rates take effect a few days after the meeting
        rows.append({"meeting_date": date.date(), "id": r["id"], "url": r["url"], "title": r["title"],
                     "rate_before": before, "rate_after": after, "change": round(after - before, 2), **tone(text)})
    df = pd.DataFrame(rows).sort_values(["meeting_date", "words"]).drop_duplicates("meeting_date", keep="last")
    df["decision"] = np.select([df.change > 0, df.change < 0], ["повышение", "снижение"], "без изменений")
    return df.reset_index(drop=True)


def read_rate_table(path: Path) -> pd.DataFrame:
    sheet = pd.read_excel(path, header=None, sheet_name=0)
    years = sheet.iloc[3].ffill()
    months = sheet.iloc[4]
    cols = {}
    for j in range(1, sheet.shape[1]):
        y = re.search(r"(20\d\d)", str(years[j]))
        mo = str(months[j]).strip().lower()
        if y and mo in MONTH_NAMES:
            cols[j] = pd.Timestamp(int(y.group(1)), MONTH_NAMES.index(mo) + 1, 1)
    out = {}
    group = ""
    for i in range(5, sheet.shape[0]):
        label = sheet.iat[i, 0]
        if not isinstance(label, str) or label.startswith("*"):
            continue
        label = label.strip()
        if not label.startswith("-"):
            group = label
            key = label
        else:
            key = f"{group} {label}"
        out[key] = pd.Series({d: pd.to_numeric(sheet.iat[i, j], errors="coerce") for j, d in cols.items()})
    return pd.DataFrame(out)


def build_monthly(steps: pd.Series, uz: pd.DataFrame) -> pd.DataFrame:
    loans = read_rate_table(RAW / "loan_rates.xlsx")
    deps = read_rate_table(RAW / "deposit_rates.xlsx")
    m = pd.DataFrame(index=loans.index.union(deps.index))
    m["loan_rate"] = loans["Все кредиты"]
    m["loan_rate_individuals"] = loans["Кредиты, выданные физическим лицам"]
    m["loan_rate_legal"] = loans["Кредиты, выданные юридическим лицам"]
    m["deposit_rate"] = deps["Все срочные депозиты"]
    m["deposit_rate_individuals"] = deps["Срочные депозиты физических лиц"]
    m["deposit_rate_legal"] = deps["Срочные депозиты юридических лиц"]
    month_end = m.index + pd.offsets.MonthEnd(0)
    m["policy_rate"] = [rate_on(steps, d) for d in month_end]
    m["uzonia"] = uz.set_index("date").uzonia.resample("MS").mean().reindex(m.index)
    m.index.name = "month"
    return m.round(3)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    steps = policy_rate_steps()
    uz = pd.read_csv(RAW / "uzonia.csv", parse_dates=["date"]).sort_values("date")
    uz["policy_rate"] = [rate_on(steps, d) for d in uz.date]
    uz.to_csv(OUT / "uzonia_daily.csv", index=False)
    dec = build_decisions(steps)
    dec.to_csv(OUT / "decisions.csv", index=False)
    mon = build_monthly(steps, uz)
    mon.to_csv(OUT / "monthly.csv")
    print(f"decisions: {len(dec)} ({dec.meeting_date.min()} .. {dec.meeting_date.max()}), "
          f"changes: {(dec.change != 0).sum()}")
    print(dec[["meeting_date", "rate_before", "rate_after", "decision", "words", "hawkish", "dovish", "tone"]].round(2).to_string(index=False))
    print(f"\nmonthly: {mon.index.min():%Y-%m} .. {mon.index.max():%Y-%m}, {len(mon)} rows")
    print(mon.iloc[[0, 12, 36, -1]].to_string())


if __name__ == "__main__":
    main()
