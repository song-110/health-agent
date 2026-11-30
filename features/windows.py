"""时间窗和取值规范。

所有分析统一遵守以下约定：
- 原始时间步长：1 分钟或事件级
- 特征时间步长：1 天
- 基线窗口：7/14/30 天
- 趋势窗口：7 天
- 关键生理信号不做插值补数
"""

from __future__ import annotations

from config.settings import FeatureConfig


FEATURE_STEP = "1D"
RAW_STEP = "1m"
MINUTES_PER_DAY = 1440


SERIES_SPECS = {
    "heart_rate": {
        "unit": "bpm",
        "raw_step": "1m",
        "feature_step": "1D",
        "aggregates": ["p50", "p90", "max", "mean"],
        "missing_policy": "no_impute",
    },
    "resting_heart_rate": {
        "unit": "bpm",
        "raw_step": "sample",
        "feature_step": "1D",
        "aggregates": ["median"],
        "missing_policy": "no_impute",
    },
    "blood_oxygen": {
        "unit": "%",
        "raw_step": "sample",
        "feature_step": "1D",
        "aggregates": ["min", "p10", "p50"],
        "alert_threshold": 92,
        "missing_policy": "no_impute",
    },
    "sleep": {
        "unit": "score_hours_percent",
        "raw_step": "night",
        "feature_step": "1D",
        "aggregates": ["score", "duration_h", "efficiency", "rdi", "snore_freq", "deep_part", "wake_count"],
        "missing_policy": "no_impute",
    },
    "sport_minute": {
        "unit": "steps_m_kcal_min",
        "raw_step": "1m",
        "feature_step": "1D",
        "aggregates": ["steps", "distance_m", "calorie", "minutes"],
        "missing_policy": "zero_when_no_record",
    },
    "stress": {
        "unit": "score",
        "raw_step": "sample",
        "feature_step": "1D",
        "aggregates": ["mean"],
        "missing_policy": "no_impute",
    },
    "active_hour": {
        "unit": "hour",
        "raw_step": "sample",
        "feature_step": "1D",
        "aggregates": ["active_hours"],
        "missing_policy": "zero_when_no_record",
    },
}


def gradient_series() -> list[str]:
    return [
        "hr_p90",
        "rest_hr_median",
        "spo2_p50",
        "sleep_score",
        "steps",
        "stress_mean",
        "active_hours",
    ]
