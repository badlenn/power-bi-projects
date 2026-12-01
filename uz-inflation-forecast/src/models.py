"""Forecasting models for year-on-year CPI inflation in Uzbekistan.

Every model has the same signature:
    forecast(df, origin, h) -> float
`df` is the full monthly table, but a model may only use rows <= origin
(enforced by `history`). It returns the forecast of cpi_yoy at origin + h months.
"""
from __future__ import annotations

import warnings

import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.model_selection import GridSearchCV, TimeSeriesSplit
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from statsmodels.tsa.statespace.sarimax import SARIMAX

TRAIN_START = pd.Timestamp("2018-01-01")  # after the Sept-2017 FX liberalisation
FEATURES = ["cpi_yoy", "core_yoy", "core_mom_3m", "exp_households_l1", "exp_business_l1",
            "policy_rate", "usd_yoy", "rub_yoy"]


def history(df: pd.DataFrame, origin: pd.Timestamp) -> pd.DataFrame:
    return df.loc[TRAIN_START:origin]


def add_features(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    # annualised 3-month core momentum
    df["core_mom_3m"] = ((1 + df["core_mom"] / 100).rolling(3).apply(np.prod, raw=True) ** 4 - 1) * 100
    # the survey for month t is published around mid t+1, i.e. after CPI for t;
    # use last month's survey so the model never sees unpublished data
    for col in ("exp_households", "exp_business"):
        df[f"{col}_l1"] = df[col].shift(1)
    return df


# ---------------------------------------------------------------- benchmarks
def naive(df, origin, h):
    """Inflation stays where it is now (random walk)."""
    return float(df.at[origin, "cpi_yoy"])


def expectations_households(df, origin, h):
    """Households' 12-month-ahead expectation taken literally as a forecast."""
    return float(df.at[origin, "exp_households"])


def expectations_business(df, origin, h):
    return float(df.at[origin, "exp_business"])


# ------------------------------------------- month-on-month models -> y/y path
def _yoy_from_mom_path(df, origin, mom_forecast: np.ndarray) -> float:
    """Roll the published y/y forward with forecast m/m and drop old months.

    yoy(t+h) = (1+yoy_t) * prod(1+m_{t+i}) / prod(1+m_{t+i-12}), i = 1..h.
    Anchoring on the published y/y avoids rounding drift in old m/m data.
    """
    h = len(mom_forecast)
    level = 1 + df.at[origin, "cpi_yoy"] / 100
    past = df.loc[:origin, "cpi_mom"].to_numpy() / 100
    for i in range(1, h + 1):
        # month t+i-12: index -12+i in `past` (always known while h <= 12)
        dropped = past[-13 + i] if i <= 12 else mom_forecast[i - 13]
        level *= (1 + mom_forecast[i - 1]) / (1 + dropped)
    return (level - 1) * 100


def seasonal_level(df, origin, h, level_window: int = 6):
    """m/m = seasonal factor of the calendar month + recent local level.

    Seasonal factors: average m/m deviation from the 12-month rolling mean,
    estimated on history only. Local level: mean seasonally adjusted m/m over
    the last `level_window` months. Transparent and robust on short samples.
    """
    hist = history(df, origin)
    mom = hist["cpi_mom"] / 100
    dev = mom - mom.rolling(12, center=True, min_periods=12).mean()
    factors = dev.groupby(dev.index.month).mean().fillna(0)
    factors -= factors.mean()
    sa = mom - mom.index.month.map(factors).to_numpy()
    level = sa.iloc[-level_window:].mean()
    months = [(origin + pd.DateOffset(months=i)).month for i in range(1, h + 1)]
    path = np.array([level + factors.get(m, 0.0) for m in months])
    return _yoy_from_mom_path(df, origin, path)


def sarima(df, origin, h):
    """Seasonal ARIMA(1,0,0)(1,0,0)12 with constant on m/m inflation."""
    mom = history(df, origin)["cpi_mom"].reset_index(drop=True) / 100
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        fit = SARIMAX(mom, order=(1, 0, 0), seasonal_order=(1, 0, 0, 12), trend="c").fit(disp=False)
    return _yoy_from_mom_path(df, origin, np.asarray(fit.forecast(h)))


# ------------------------------------------------- direct regression models
def _direct_xy(df, origin, h):
    """Training pairs (features at s, change in y/y from s to s+h) with s+h <= origin."""
    hist = history(df, origin)
    target = hist["cpi_yoy"].shift(-h) - hist["cpi_yoy"]
    data = hist[FEATURES].assign(target=target).dropna()
    x_now = df.loc[[origin], FEATURES]
    return data[FEATURES], data["target"], x_now


def ridge(df, origin, h):
    x, y, x_now = _direct_xy(df, origin, h)
    if x_now.isna().any(axis=None) or len(x) < 24:
        return np.nan
    model = GridSearchCV(make_pipeline(StandardScaler(), Ridge()),
                         {"ridge__alpha": np.logspace(-1, 3, 13)},
                         cv=TimeSeriesSplit(n_splits=4), scoring="neg_mean_squared_error")
    model.fit(x, y)
    return float(df.at[origin, "cpi_yoy"] + model.predict(x_now)[0])


def lightgbm(df, origin, h):
    x, y, x_now = _direct_xy(df, origin, h)
    if x_now.isna().any(axis=None) or len(x) < 24:
        return np.nan
    model = lgb.LGBMRegressor(n_estimators=300, learning_rate=0.03, num_leaves=4,
                              min_child_samples=8, subsample=0.8, subsample_freq=1,
                              colsample_bytree=0.8, random_state=0, n_jobs=1, verbose=-1)
    model.fit(x, y)
    return float(df.at[origin, "cpi_yoy"] + model.predict(x_now)[0])


def combo(df, origin, h):
    """Equal-weight average, fixed in advance (no weights fitted on test data)."""
    parts = [seasonal_level(df, origin, h), sarima(df, origin, h), ridge(df, origin, h)]
    parts = [p for p in parts if np.isfinite(p)]
    return float(np.mean(parts))


MODELS = {
    "naive": naive,
    "seasonal_level": seasonal_level,
    "sarima": sarima,
    "ridge": ridge,
    "lightgbm": lightgbm,
    "combo": combo,
}
EXPECTATION_BENCHMARKS = {
    "exp_households": expectations_households,
    "exp_business": expectations_business,
}
