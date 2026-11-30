"""健康智能体标准化数据模型。

模型命名和字段设计尽量贴近可观测的健康数据契约：
- 时间统一使用 ISO 8601；
- 数值统一保留单位；
- 每条数据记录来源和覆盖质量；
- 风险事件只做提示，不做诊断。
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field
from typing import Any, Optional


@dataclass
class DataEnvelope:
    """所有数据包的统一外壳，用于版本化和溯源。"""

    schema_version: str = "1.0.0"
    subject_id: str = "huawei_health_export"
    timezone: str = "+08:00"
    generated_at: str = ""
    data_source: str = "huawei_health"
    data_quality: dict = field(default_factory=dict)
    payload: Any = None


@dataclass
class HeartRateSummary:
    p50: Optional[float] = None
    p90: Optional[float] = None
    max: Optional[float] = None
    mean: Optional[float] = None
    sample_count: int = 0
    coverage_ratio: float = 0.0


@dataclass
class RestingHeartRateSummary:
    median: Optional[float] = None
    sample_count: int = 0


@dataclass
class Spo2Summary:
    min: Optional[float] = None
    p10: Optional[float] = None
    p50: Optional[float] = None
    sample_count: int = 0
    coverage_ratio: float = 0.0
    below_92_count: int = 0


@dataclass
class SleepSummary:
    score: Optional[float] = None
    duration_h: Optional[float] = None
    efficiency: Optional[float] = None
    rdi: Optional[float] = None
    snore_freq: Optional[float] = None
    deep_part: Optional[float] = None
    wake_count: Optional[float] = None
    sample_count: int = 0


@dataclass
class SportSummary:
    steps: int = 0
    distance_m: float = 0.0
    calorie: int = 0
    minutes: int = 0
    sample_count: int = 0


@dataclass
class StressSummary:
    mean: Optional[float] = None
    sample_count: int = 0


@dataclass
class ActiveHourSummary:
    active_hours: int = 0
    sample_count: int = 0


@dataclass
class AlertSummary:
    high: int = 0
    low: int = 0


@dataclass
class QualitySummary:
    valid: bool = True
    missing_ratio: float = 0.0
    notes: list = field(default_factory=list)


@dataclass
class DailyFeature:
    """一天内归一化后的健康特征。"""

    date: str
    heart_rate: HeartRateSummary = field(default_factory=HeartRateSummary)
    resting_heart_rate: RestingHeartRateSummary = field(default_factory=RestingHeartRateSummary)
    spo2: Spo2Summary = field(default_factory=Spo2Summary)
    sleep: SleepSummary = field(default_factory=SleepSummary)
    sport: SportSummary = field(default_factory=SportSummary)
    stress: StressSummary = field(default_factory=StressSummary)
    active_hour: ActiveHourSummary = field(default_factory=ActiveHourSummary)
    alerts: AlertSummary = field(default_factory=AlertSummary)
    quality: QualitySummary = field(default_factory=QualitySummary)
    gradients: dict = field(default_factory=dict)
    risk_scores: dict = field(default_factory=dict)


@dataclass
class DailyFeatureFrame:
    """按天对齐后的特征帧。"""

    features: list = field(default_factory=list)
    metadata: dict = field(default_factory=dict)

    def sorted_features(self) -> list:
        return sorted(self.features, key=lambda item: item.date)


@dataclass
class AnomalySignal:
    signal_id: str
    date: str
    series: str
    value: Optional[float]
    baseline: Optional[float]
    threshold: float
    method: str
    direction: str
    severity: str = "medium"
    evidence: dict = field(default_factory=dict)


@dataclass
class RiskEvent:
    event_id: str
    generated_at: str
    severity: str
    primary_hypothesis: str
    window_start: str
    window_end: str
    signals: list = field(default_factory=list)
    rules: list = field(default_factory=list)
    summary: str = ""


@dataclass
class DynamicAlert:
    alert_id: str
    generated_at: str
    severity: str
    indicator: str
    value: Optional[float]
    threshold: float
    window_days: int
    window_start: str
    window_end: str
    dimensions: list = field(default_factory=list)
    message: str = ""
    basis: str = ""


@dataclass
class DynamicReport:
    report_id: str
    generated_at: str
    date: str
    window_start: str
    window_end: str
    severity: str
    alert_count: int
    dimensions: list = field(default_factory=list)
    indicators: list = field(default_factory=list)
    risk_analysis: str = ""
    suggestion: str = ""


@dataclass
class SlowBrainRequest:
    feature_window: list = field(default_factory=list)
    events: list = field(default_factory=list)
    metadata: dict = field(default_factory=dict)
    prompt: str = ""


@dataclass
class SlowBrainResponse:
    content: str
    model: str = ""
    raw: dict = field(default_factory=dict)
    generated_at: str = ""
