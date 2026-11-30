"""快脑组合风险引擎。"""

from __future__ import annotations

import datetime as dt
import uuid
from collections import Counter

from config.settings import FeatureConfig
from fast_brain.base import AnomalyDetector, RiskEngine
from fast_brain.detectors import BaselineZScoreDetector, ThresholdRuleDetector, TrendDetector
from fast_brain.risk_rules import get_default_rules
from schema.models import AnomalySignal, DailyFeatureFrame, RiskEvent

TZ = dt.timezone(dt.timedelta(hours=8))
SEVERITY_WEIGHT = {"low": 1, "medium": 2, "high": 3}


class FastBrainEngine(RiskEngine):
    def __init__(self, config: FeatureConfig, detectors: list[AnomalyDetector] | None = None):
        self.config = config
        self.detectors = detectors or [
            BaselineZScoreDetector(config),
            ThresholdRuleDetector(get_default_rules()),
            TrendDetector(config),
        ]

    def run(self, frame: DailyFeatureFrame) -> list[RiskEvent]:
        features = frame.sorted_features()
        events: list[RiskEvent] = []
        for index, feature in enumerate(features):
            signals: list[AnomalySignal] = []
            for detector in self.detectors:
                signals.extend(detector.detect(frame, index))
            if not signals:
                continue
            max_severity = max(SEVERITY_WEIGHT.get(s.severity, 0) for s in signals)
            min_severity = SEVERITY_WEIGHT.get(self.config.min_event_severity, 2)
            if max_severity < min_severity:
                continue
            events.append(self._build_event(feature, signals, features))
        return events

    def _build_event(self, feature, signals: list[AnomalySignal], features) -> RiskEvent:
        hypotheses = Counter(s.evidence.get("hypothesis") for s in signals if s.evidence.get("hypothesis"))
        if not hypotheses:
            hypotheses = Counter(s.series for s in signals)
        primary = hypotheses.most_common(1)[0][0]
        severity = max(signals, key=lambda s: SEVERITY_WEIGHT.get(s.severity, 0)).severity
        # 使用当前索引向前 6 天作为事件窗口，只用于展示
        date_obj = dt.datetime.strptime(feature.date, "%Y-%m-%d").date()
        window_start_date = (date_obj - dt.timedelta(days=6)).isoformat()
        series_names = ", ".join(sorted({s.series for s in signals}))
        return RiskEvent(
            event_id=f"EVT-{feature.date}-{uuid.uuid4().hex[:8].upper()}",
            generated_at=dt.datetime.now(tz=TZ).isoformat(),
            severity=severity,
            primary_hypothesis=primary,
            window_start=window_start_date,
            window_end=feature.date,
            signals=[s for s in signals],
            rules=[s.evidence.get("rule_id") for s in signals if s.evidence.get("rule_id")],
            summary=f"检测到异常信号：{series_names}；主要风险假设：{primary}",
        )
