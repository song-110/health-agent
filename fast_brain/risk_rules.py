"""默认风险规则。

所有阈值都是可配置的，不是诊断标准。
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class RiskRule:
    rule_id: str
    series: str
    op: str
    threshold: float
    severity: str
    hypothesis: str
    description: str


def get_default_rules() -> list[RiskRule]:
    return [
        RiskRule("spo2_low", "spo2_p50", "lt", 92.0, "high", "hypoxia", "血氧中位数低于 92%"),
        RiskRule("spo2_low_min", "spo2_min", "lt", 88.0, "high", "hypoxia", "最低血氧低于 88%"),
        RiskRule("rdi_high", "sleep_rdi", "gt", 15.0, "high", "sleep_apnea", "RDI 高于 15"),
        RiskRule("snore_high", "snore_freq", "gt", 20.0, "medium", "sleep_apnea", "打鼾频率偏高"),
        RiskRule("sleep_score_low", "sleep_score", "lt", 50.0, "medium", "sleep_disorder", "睡眠评分低于 50"),
        RiskRule("high_alert_cluster", "high_alert", "gt", 3.0, "high", "arrhythmia", "单日心率过高告警集中出现"),
    ]
