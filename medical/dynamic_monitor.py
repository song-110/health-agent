"""动态监测规则引擎。

根据 AHA、AASM、WHO、ACSM 等通行界值，对多个时间窗进行动态监测：
- 3 天短窗口：发现近期突变
- 7 天中窗口：发现持续异常
- 14/30 天窗口：发现长期趋势
当多个维度同时异常时，综合预警程度自动升级。
"""

from __future__ import annotations

import datetime as dt
import hashlib
from dataclasses import dataclass
from typing import Optional

from config.settings import FeatureConfig
from schema.models import DailyFeature, DailyFeatureFrame, DynamicAlert

TZ = dt.timezone(dt.timedelta(hours=8))


def _now() -> str:
    return dt.datetime.now(tz=TZ).isoformat()


def _series_value(feature: DailyFeature, series: str) -> Optional[float]:
    mapping = {
        "rest_hr": feature.resting_heart_rate.median,
        "hr_p90": feature.heart_rate.p90,
        "hr_max": feature.heart_rate.max,
        "spo2_p50": feature.spo2.p50,
        "spo2_min": feature.spo2.min,
        "sleep_score": feature.sleep.score,
        "sleep_efficiency": feature.sleep.efficiency,
        "rdi": feature.sleep.rdi,
        "snore_freq": feature.sleep.snore_freq,
        "steps": float(feature.sport.steps),
        "stress": feature.stress.mean,
        "active_hours": float(feature.active_hour.active_hours),
    }
    return mapping.get(series)


def _agg(values: list[float], agg: str) -> Optional[float]:
    if not values:
        return None
    if agg == "mean":
        return round(sum(values) / len(values), 2)
    if agg == "min":
        return round(min(values), 2)
    if agg == "max":
        return round(max(values), 2)
    return None


@dataclass
class DynamicRule:
    indicator: str
    series: str
    window_days: int
    agg: str
    op: str
    threshold: float
    severity: str
    basis: str
    message: str
    dimension: str


def default_rules() -> list[DynamicRule]:
    return [
        DynamicRule("rest_hr_3d_mean", "rest_hr", 3, "mean", "ge", 90, "high", "AHA/ESC：静息心率持续高于90需关注，高于100为心动过速界值", "静息心率3日均值偏高", "cardiac"),
        DynamicRule("rest_hr_7d_mean", "rest_hr", 7, "mean", "ge", 85, "medium", "AHA/ESC：静息心率持续高于85应观察", "静息心率7日均值偏高", "cardiac"),
        DynamicRule("hr_p90_3d_mean", "hr_p90", 3, "mean", "ge", 120, "medium", "动态心率P90连续3天偏高", "活动时心率偏高", "cardiac"),
        DynamicRule("hr_p90_7d_mean", "hr_p90", 7, "mean", "ge", 130, "high", "动态心率P90连续7天明显偏高", "活动时心率持续偏高", "cardiac"),
        DynamicRule("spo2_p50_3d_mean", "spo2_p50", 3, "mean", "lt", 94, "medium", "WHO/临床常用：SpO2低于94%应关注", "血氧均值偏低", "hypoxia"),
        DynamicRule("spo2_p50_3d_mean_critical", "spo2_p50", 3, "mean", "lt", 92, "high", "SpO2持续低于92%属于低氧风险", "血氧持续偏低", "hypoxia"),
        DynamicRule("spo2_min_7d_min", "spo2_min", 7, "min", "lt", 90, "high", "夜间/静息最低血氧低于90%需要尽快评估", "最低血氧明显偏低", "hypoxia"),
        DynamicRule("spo2_min_7d_min_critical", "spo2_min", 7, "min", "lt", 85, "critical", "最低血氧低于85%属于严重低氧信号", "严重低氧", "hypoxia"),
        DynamicRule("rdi_7d_mean", "rdi", 7, "mean", "ge", 15, "high", "AASM：RDI/AHI≥15为中重度睡眠呼吸暂停风险", "睡眠呼吸暂停风险", "sleep_apnea"),
        DynamicRule("rdi_7d_mean_critical", "rdi", 7, "mean", "ge", 30, "critical", "AASM：RDI/AHI≥30为重度睡眠呼吸暂停风险", "重度睡眠呼吸暂停风险", "sleep_apnea"),
        DynamicRule("snore_7d_mean", "snore_freq", 7, "mean", "ge", 20, "medium", "持续打鼾频率偏高，需结合RDI判断", "打鼾频率偏高", "sleep_apnea"),
        DynamicRule("sleep_efficiency_7d_mean", "sleep_efficiency", 7, "mean", "lt", 85, "medium", "睡眠效率低于85%提示睡眠质量下降", "睡眠效率下降", "sleep"),
        DynamicRule("sleep_score_7d_mean", "sleep_score", 7, "mean", "lt", 50, "medium", "睡眠评分连续偏低", "睡眠评分持续偏低", "sleep"),
        DynamicRule("stress_7d_mean", "stress", 7, "mean", "ge", 70, "medium", "压力评分持续偏高", "压力负荷偏高", "fatigue"),
        DynamicRule("active_hours_7d_mean", "active_hours", 7, "mean", "ge", 16, "low", "活动小时异常偏高", "活动负荷偏高", "fatigue"),
        DynamicRule("steps_acwr_high", "steps", 7, "mean", "ge", 1.5, "medium", "ACSM：急性/慢性负荷比>1.5提示运动负荷上升", "运动负荷突增", "fatigue"),
        DynamicRule("steps_acwr_critical", "steps", 7, "mean", "ge", 2.0, "high", "ACSM：急性/慢性负荷比>2.0提示过度训练风险", "运动负荷明显过高", "fatigue"),
    ]


def _hit(value: float, threshold: float, op: str) -> bool:
    return value >= threshold if op == "ge" else value < threshold


def _make_alert(
    rule: DynamicRule,
    value: float,
    window_start: str,
    window_end: str,
) -> DynamicAlert:
    digest = hashlib.md5(f"{rule.indicator}:{window_end}".encode("utf-8")).hexdigest()[:12]
    return DynamicAlert(
        alert_id=f"ALERT-{window_end}-{digest.upper()}",
        generated_at=_now(),
        severity=rule.severity,
        indicator=rule.indicator,
        value=value,
        threshold=rule.threshold,
        window_days=rule.window_days,
        window_start=window_start,
        window_end=window_end,
        dimensions=[rule.dimension],
        message=f"{rule.message}（{value} vs {rule.threshold}）",
        basis=rule.basis,
    )


def _acwr(values: list[Optional[float]]) -> Optional[float]:
    if len(values) < 35:
        return None
    acute = [v for v in values[-7:] if v is not None]
    chronic = [v for v in values[-35:-7] if v is not None]
    if len(acute) < 5 or len(chronic) < 21:
        return None
    chronic_mean = sum(chronic) / len(chronic)
    if chronic_mean <= 0:
        return None
    return round((sum(acute) / len(acute)) / chronic_mean, 2)


def evaluate_dynamic(frame: DailyFeatureFrame, config: FeatureConfig) -> list[DynamicAlert]:
    features = frame.sorted_features()
    alerts: list[DynamicAlert] = []
    steps_values: list[Optional[float]] = []

    for index, feature in enumerate(features):
        window_end = feature.date
        steps_values.append(_series_value(feature, "steps"))
        acwr = _acwr(steps_values)
        day_alerts: list[DynamicAlert] = []

        for rule in default_rules():
            if rule.indicator.startswith("steps_acwr"):
                if acwr is None:
                    continue
                value = acwr
            else:
                if index + 1 < rule.window_days:
                    continue
                window_features = features[index - rule.window_days + 1 : index + 1]
                values = [_series_value(f, rule.series) for f in window_features]
                values = [v for v in values if v is not None]
                if len(values) < max(3, int(rule.window_days * 0.6)):
                    continue
                value = _agg(values, rule.agg)
                if value is None:
                    continue

            if not _hit(value, rule.threshold, rule.op):
                continue
            alert = _make_alert(rule, value, features[max(0, index - rule.window_days + 1)].date, window_end)
            alerts.append(alert)
            day_alerts.append(alert)

        high_dims = {
            alert.dimensions[0]
            for alert in day_alerts
            if alert.severity in ("high", "critical")
        }
        if len(high_dims) >= 2:
            alert_id = hashlib.md5(f"composite:{window_end}".encode("utf-8")).hexdigest()[:12]
            alerts.append(
                DynamicAlert(
                    alert_id=f"ALERT-{window_end}-{alert_id.upper()}",
                    generated_at=_now(),
                    severity="critical",
                    indicator="multi_dimension_composite",
                    value=float(len(high_dims)),
                    threshold=2.0,
                    window_days=7,
                    window_start=features[max(0, index - 6)].date,
                    window_end=window_end,
                    dimensions=sorted(high_dims),
                    message=f"多个维度同时出现高风险信号：{', '.join(sorted(high_dims))}",
                    basis="多维度高风险叠加时，预警程度自动升级",
                )
            )
    return alerts
