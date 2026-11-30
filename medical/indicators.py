"""医学指标阈值与单位规范。

这些阈值参考常见临床筛查/风险提示界值，不作为诊断标准。
"""

from __future__ import annotations


class MedicalIndicators:
    # 心率
    REST_HR_ELEVATED_BPM = 85
    REST_HR_HIGH_BPM = 95
    HR_P90_ELEVATED_BPM = 120
    HR_P90_HIGH_BPM = 140
    HR_ALERT_CLUSTER = 3

    # 血氧
    SPO2_WATCH_PERCENT = 94
    SPO2_LOW_PERCENT = 92
    SPO2_CRITICAL_PERCENT = 90
    SPO2_MIN_CRITICAL_PERCENT = 85
    SPO2_DIP_COUNT = 5

    # 睡眠
    RDI_MILD = 5
    RDI_MODERATE = 15
    RDI_SEVERE = 30
    SNORE_HIGH = 20
    SLEEP_SCORE_LOW = 50
    SLEEP_SCORE_WATCH = 60
    SLEEP_EFFICIENCY_LOW = 80
    DEEP_PART_LOW = 60

    # 运动与疲劳
    STRESS_HIGH = 70
    ACWR_HIGH = 1.5
    ACWR_CRITICAL = 2.0
    STEPS_SURGE_DAILY = 1500


def severity_label(score: float) -> str:
    if score < 20:
        return "low"
    if score < 50:
        return "medium"
    if score < 75:
        return "high"
    return "critical"
