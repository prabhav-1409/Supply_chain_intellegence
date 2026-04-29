"""
Demand forecasting using Holt-Winters triple exponential smoothing.
Falls back to simple trend if statsmodels is unavailable or data is insufficient.
"""
from __future__ import annotations

import json
import logging
import pathlib
from typing import Any

import numpy as np

logger = logging.getLogger(__name__)

_SEED_PATH = pathlib.Path(__file__).parents[3] / "data" / "seed_forecast.json"

# Cache loaded seed
_SEED: dict[str, list[float]] | None = None


def _load_seed() -> dict[str, list[float]]:
    global _SEED
    if _SEED is not None:
        return _SEED
    if _SEED_PATH.exists():
        with _SEED_PATH.open() as f:
            _SEED = json.load(f)
    else:
        # Generate synthetic 52-week baseline if file missing
        rng = np.random.default_rng(42)
        base = 1200.0
        trend = 3.5  # units/week
        seasonal = np.array([
            0.85, 0.87, 0.90, 0.93, 0.96, 0.98, 1.00,
            1.02, 1.05, 1.08, 1.10, 1.12, 1.15, 1.12,
            1.10, 1.08, 1.05, 1.02, 0.98, 0.96, 0.93,
            0.90, 0.88, 0.86, 0.85, 0.88, 0.92, 0.97,
            1.02, 1.08, 1.14, 1.20, 1.22, 1.18, 1.15,
            1.12, 1.08, 1.05, 1.02, 1.00, 0.98, 0.96,
            0.95, 0.97, 1.00, 1.03, 1.06, 1.08, 1.10,
            1.08, 1.05, 1.02,
        ])
        history: list[float] = []
        for i in range(52):
            noise = rng.normal(0, 30)
            val = (base + trend * i) * seasonal[i] + noise
            history.append(round(max(val, 100), 2))

        _SEED = {
            "it_hardware": history,
            "semiconductors": [round(v * 0.42, 2) for v in history],
            "logistics": [round(v * 0.31, 2) for v in history],
            "raw_materials": [round(v * 0.18, 2) for v in history],
        }
    return _SEED


def holt_winters_forecast(
    history: list[float],
    periods: int = 12,
    seasonal_periods: int = 52,
) -> dict[str, Any]:
    """
    Runs Holt-Winters ExponentialSmoothing.
    Returns forecast + confidence interval.
    """
    try:
        from statsmodels.tsa.holtwinters import ExponentialSmoothing
        import warnings

        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            model = ExponentialSmoothing(
                history,
                trend="add",
                seasonal="add" if len(history) >= seasonal_periods * 2 else None,
                seasonal_periods=seasonal_periods if len(history) >= seasonal_periods * 2 else None,
                initialization_method="estimated",
            )
            fit = model.fit(optimized=True, use_brute=False)
            forecast = fit.forecast(periods).tolist()

            # Prediction interval (approx ±1.96σ)
            residuals = fit.resid.tolist()
            sigma = float(np.std(residuals))
            ci_lower = [round(f - 1.96 * sigma, 2) for f in forecast]
            ci_upper = [round(f + 1.96 * sigma, 2) for f in forecast]

        return {
            "method": "holt_winters",
            "forecast": [round(f, 2) for f in forecast],
            "ci_lower": ci_lower,
            "ci_upper": ci_upper,
            "sigma": round(sigma, 2),
        }

    except Exception as e:
        logger.warning(f"Holt-Winters fallback to linear trend: {e}")
        return _linear_trend_forecast(history, periods)


def _linear_trend_forecast(history: list[float], periods: int) -> dict[str, Any]:
    n = len(history)
    x = np.arange(n)
    coeffs = np.polyfit(x, history, 1)
    future_x = np.arange(n, n + periods)
    forecast = [round(float(np.polyval(coeffs, xi)), 2) for xi in future_x]
    sigma = float(np.std(np.array(history) - np.polyval(coeffs, x)))
    return {
        "method": "linear_trend",
        "forecast": forecast,
        "ci_lower": [round(f - 1.96 * sigma, 2) for f in forecast],
        "ci_upper": [round(f + 1.96 * sigma, 2) for f in forecast],
        "sigma": round(sigma, 2),
    }


def apply_event_shock(
    forecast: dict[str, Any],
    shock_pct: float,
    phase_mult: float,
    ramp_weeks: int = 4,
) -> dict[str, Any]:
    """
    Applies an event shock to the forecast with gradual ramp-in.
    shock_pct: negative = demand drop, positive = demand spike
    """
    adjusted = []
    factor = shock_pct / 100 * phase_mult
    fcast = forecast["forecast"]
    for i, val in enumerate(fcast):
        ramp = min(1.0, (i + 1) / ramp_weeks)
        adj = val * (1 + factor * ramp)
        adjusted.append(round(adj, 2))
    return {**forecast, "forecast_shocked": adjusted, "shock_pct": shock_pct}


def get_full_forecast(
    category: str = "it_hardware",
    shock_pct: float = 0.0,
    phase_mult: float = 1.0,
    horizon_weeks: int = 12,
) -> dict[str, Any]:
    """
    Main entry point: loads seed history, runs Holt-Winters, optionally applies shock.
    """
    seed = _load_seed()
    history = seed.get(category, seed.get("it_hardware", []))
    result = holt_winters_forecast(history, periods=horizon_weeks)

    if shock_pct != 0.0:
        result = apply_event_shock(result, shock_pct, phase_mult)

    result["history"] = history[-26:]  # last 26 weeks for chart
    result["category"] = category
    result["horizon_weeks"] = horizon_weeks
    return result
