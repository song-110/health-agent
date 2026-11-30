"""梯度计算规范。

梯度使用 7 天线性回归斜率，单位为“每自然日变化量”。
不允许对缺失关键信号插值；有效天数不足时不计算梯度。
"""

from __future__ import annotations

from typing import Optional

from config.settings import FeatureConfig
from features.windows import gradient_series
from schema.models import DailyFeature, DailyFeatureFrame


def linear_slope(values: list[Optional[float]]) -> Optional[float]:
    points = [(i, v) for i, v in enumerate(values) if v is not None]
    if len(points) < 2:
        return None
    n = len(points)
    x_mean = sum(p[0] for p in points) / n
    y_mean = sum(p[1] for p in points) / n
    numerator = sum((x - x_mean) * (y - y_mean) for x, y in points)
    denominator = sum((x - x_mean) ** 2 for x, _ in points)
    if denominator == 0:
        return None
    return numerator / denominator


def series_value(feature: DailyFeature, series: str) -> Optional[float]:
    mapping = {
        "hr_p90": feature.heart_rate.p90,
        "hr_max": feature.heart_rate.max,
        "rest_hr_median": feature.resting_heart_rate.median,
        "spo2_p50": feature.spo2.p50,
        "sleep_score": feature.sleep.score,
        "steps": float(feature.sport.steps),
        "stress_mean": feature.stress.mean,
        "active_hours": float(feature.active_hour.active_hours),
    }
    return mapping.get(series)


def attach_gradients(frame: DailyFeatureFrame, config: FeatureConfig) -> None:
    features = frame.sorted_features()
    window = config.trend_window_days
    for i, feature in enumerate(features):
        start = max(0, i - window + 1)
        window_features = features[start : i + 1]
        for series in gradient_series():
            values = [series_value(item, series) for item in window_features]
            valid_days = sum(1 for v in values if v is not None)
            if valid_days < config.min_days_for_trend:
                feature.gradients[series] = None
            else:
                slope = linear_slope(values)
                feature.gradients[series] = round(slope, 4) if slope is not None else None
