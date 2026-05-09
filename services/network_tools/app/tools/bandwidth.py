"""Bandwidth utilization forecaster (ARIMA/Holt-Winters)."""
import pandas as pd
from statsmodels.tsa.holtwinters import ExponentialSmoothing
from typing import List, Dict, Any


def forecast_saturation(samples: List[Dict], capacity_mbps: float,
                       horizon_steps: int = 24) -> Dict[str, Any]:
    """samples: [{ts: iso, mbps: float}, ...] sorted ascending."""
    if len(samples) < 12:
        return {"error": "need >= 12 samples"}
    df = pd.DataFrame(samples)
    df["ts"] = pd.to_datetime(df["ts"])
    df = df.set_index("ts").sort_index()
    try:
        model = ExponentialSmoothing(df["mbps"], trend="add",
                                     seasonal=None).fit(optimized=True)
    except Exception as e:
        return {"error": str(e)}
    forecast = model.forecast(horizon_steps)
    saturation_step = None
    for i, v in enumerate(forecast.values):
        if v >= capacity_mbps * 0.9:
            saturation_step = i; break
    return {
        "current_avg_mbps": round(df["mbps"].mean(), 2),
        "trend": "rising" if model.params.get("smoothing_trend", 0) > 0 else "stable",
        "forecast_mbps": [round(x, 2) for x in forecast.tolist()],
        "saturation_at_step": saturation_step,
        "capacity_mbps": capacity_mbps,
    }