"""快脑检测器实现。"""

from __future__ import annotations

import uuid
from typing import Optional

from config.settings import FeatureConfig
from fast_brain.base import AnomalyDetector
from fast_brain.risk_rules import RiskRule, get_default_rules
from features.gradients import series_value
from schema.models import AnomalySignal, DailyFeature, DailyFeatureFrame


def _feature_series_value(feature: DailyFeature, series: str) -> Optional[float]:
    mapping = {
        "hr_p90": feature.heart_rate.p90,
        "hr_max": feature.heart_rate.max,
        "rest_hr_median": feature.resting_heart_rate.median,
        "spo2_p50": feature.spo2.p50,
        "spo2_min": feature.spo2.min,
        "sleep_score": feature.sleep.score,
        "sleep_rdi": feature.sleep.rdi,
        "snore_freq": feature.sleep.snore_freq,
        "sleep_efficiency": feature.sleep.efficiency,
        "steps": float(feature.sport.steps),
        "stress_mean": feature.stress.mean,
        "high_alert": float(feature.alerts.high),
    }
    return mapping.get(series)


class BaselineZScoreDetector(AnomalyDetector):
    """基于个人历史基线的稳健 z-score 检测，使用中位数和 MAD。"""

    def __init__(self, config: FeatureConfig):
        self.config = config
        self.series = ["rest_hr_median", "hr_p90", "spo2_p50", "sleep_score", "steps", "stress_mean"]

    def detect(self, frame: DailyFeatureFrame, index: int) -> list[AnomalySignal]:
        features = frame.sorted_features()
        if index <= 0:
            return []
        current = features[index]
        baseline_window = self.config.baseline_windows_days[0]
        baseline_features = features[max(0, index - baseline_window) : index]
        signals: list[AnomalySignal] = []

        for series in self.series:
            baseline_values = [series_value(f, series) for f in baseline_features]
            baseline_values = [v for v in baseline_values if v is not None]
            if len(baseline_values) < self.config.min_days_for_trend:
                continue
            baseline_values.sort()
            median = baseline_values[len(baseline_values) // 2]
            mad = sorted(abs(v - median) for v in baseline_values)[len(baseline_values) // 2]
            scale = 1.4826 * mad + 1e-6
            value = series_value(current, series)
            if value is None:
                continue
            z = (value - median) / scale
            if abs(z) < self.config.z_score_threshold:
                continue
            direction = "high" if z > 0 else "low"
            signals.append(
                AnomalySignal(
                    signal_id=str(uuid.uuid4()),
                    date=current.date,
                    series=series,
                    value=round(value, 2),
                    baseline=round(median, 2),
                    threshold=round(self.config.z_score_threshold, 2),
                    method="baseline_zscore_mad",
                    direction=direction,
                    severity="low",
                    evidence={"z_score": round(z, 2)},
                )
            )
        return signals


class ThresholdRuleDetector(AnomalyDetector):
    """阈值规则检测器，规则可从配置或风险规则接口扩展。"""

    def __init__(self, rules: list[RiskRule] | None = None):
        self.rules = rules or get_default_rules()

    def detect(self, frame: DailyFeatureFrame, index: int) -> list[AnomalySignal]:
        features = frame.sorted_features()
        feature = features[index]
        signals: list[AnomalySignal] = []
        for rule in self.rules:
            value = _feature_series_value(feature, rule.series)
            if value is None:
                continue
            hit = value < rule.threshold if rule.op == "lt" else value > rule.threshold
            if not hit:
                continue
            signals.append(
                AnomalySignal(
                    signal_id=str(uuid.uuid4()),
                    date=feature.date,
                    series=rule.series,
                    value=round(value, 2),
                    baseline=None,
                    threshold=rule.threshold,
                    method="threshold_rule",
                    direction="low" if rule.op == "lt" else "high",
                    severity=rule.severity,
                    evidence={"rule_id": rule.rule_id, "description": rule.description, "hypothesis": rule.hypothesis},
                )
            )
        return signals


class TrendDetector(AnomalyDetector):
    """梯度趋势检测器。"""

    def __init__(self, config: FeatureConfig):
        self.config = config
        self.rules = {
            "hr_p90": 1.5,
            "rest_hr_median": 1.0,
            "spo2_p50": -0.5,
            "sleep_score": -2.0,
            "steps": 1500.0,
            "stress_mean": 1.0,
        }

    def detect(self, frame: DailyFeatureFrame, index: int) -> list[AnomalySignal]:
        features = frame.sorted_features()
        feature = features[index]
        signals: list[AnomalySignal] = []
        for series, threshold in self.rules.items():
            gradient = feature.gradients.get(series)
            if gradient is None:
                continue
            hit = gradient >= threshold if threshold >= 0 else gradient <= threshold
            if not hit:
                continue
            signals.append(
                AnomalySignal(
                    signal_id=str(uuid.uuid4()),
                    date=feature.date,
                    series=series,
                    value=gradient,
                    baseline=None,
                    threshold=threshold,
                    method="linear_trend_slope",
                    direction="high" if threshold >= 0 else "low",
                    severity="low",
                    evidence={"window_days": self.config.trend_window_days},
                )
            )
        return signals
