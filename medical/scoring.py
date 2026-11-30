"""医学风险评分器。

输出 0-100 的分域评分，供快脑和慢脑共同使用。
"""

from __future__ import annotations

from medical.indicators import MedicalIndicators, severity_label
from schema.models import DailyFeature


def clamp(value: float) -> float:
    return max(0.0, min(100.0, value))


def cardiac_score(feature: DailyFeature) -> float:
    score = 0.0
    rest = feature.resting_heart_rate.median
    hr90 = feature.heart_rate.p90
    if rest is not None:
        if rest >= MedicalIndicators.REST_HR_HIGH_BPM:
            score += 50
        elif rest >= MedicalIndicators.REST_HR_ELEVATED_BPM:
            score += 25
    if hr90 is not None:
        if hr90 >= MedicalIndicators.HR_P90_HIGH_BPM:
            score += 40
        elif hr90 >= MedicalIndicators.HR_P90_ELEVATED_BPM:
            score += 20
    if feature.alerts.high >= MedicalIndicators.HR_ALERT_CLUSTER:
        score += 30
    if (feature.gradients.get("rest_hr_median") or 0) >= 1.0:
        score += 15
    if (feature.gradients.get("steps") or 0) >= MedicalIndicators.STEPS_SURGE_DAILY:
        score += 10
    return clamp(score)


def hypoxia_score(feature: DailyFeature) -> float:
    score = 0.0
    p50 = feature.spo2.p50
    min_spo2 = feature.spo2.min
    if p50 is not None:
        if p50 < MedicalIndicators.SPO2_CRITICAL_PERCENT:
            score += 80
        elif p50 < MedicalIndicators.SPO2_LOW_PERCENT:
            score += 60
        elif p50 < MedicalIndicators.SPO2_WATCH_PERCENT:
            score += 30
    if min_spo2 is not None:
        if min_spo2 < MedicalIndicators.SPO2_MIN_CRITICAL_PERCENT:
            score += 70
        elif min_spo2 < MedicalIndicators.SPO2_CRITICAL_PERCENT:
            score += 40
    if feature.spo2.below_92_count >= MedicalIndicators.SPO2_DIP_COUNT:
        score += 20
    if (feature.gradients.get("spo2_p50") or 0) <= -0.5:
        score += 15
    return clamp(score)


def sleep_apnea_score(feature: DailyFeature) -> float:
    score = 0.0
    rdi = feature.sleep.rdi
    if rdi is not None:
        if rdi >= MedicalIndicators.RDI_SEVERE:
            score += 80
        elif rdi >= MedicalIndicators.RDI_MODERATE:
            score += 60
        elif rdi >= MedicalIndicators.RDI_MILD:
            score += 25
    if (feature.sleep.snore_freq or 0) >= MedicalIndicators.SNORE_HIGH:
        score += 20
    if (feature.sleep.score or 0) < MedicalIndicators.SLEEP_SCORE_LOW:
        score += 20
    if (feature.sleep.efficiency or 0) < MedicalIndicators.SLEEP_EFFICIENCY_LOW:
        score += 15
    if (feature.sleep.deep_part or 0) < MedicalIndicators.DEEP_PART_LOW:
        score += 10
    return clamp(score)


def fatigue_score(feature: DailyFeature) -> float:
    score = 0.0
    if (feature.stress.mean or 0) >= MedicalIndicators.STRESS_HIGH:
        score += 30
    if (feature.sleep.score or 0) < MedicalIndicators.SLEEP_SCORE_WATCH:
        score += 20
    if (feature.gradients.get("rest_hr_median") or 0) >= 1.0:
        score += 20
    if (feature.gradients.get("steps") or 0) >= MedicalIndicators.STEPS_SURGE_DAILY:
        score += 20
    if (feature.gradients.get("stress_mean") or 0) >= 1.0:
        score += 10
    return clamp(score)


def composite_score(feature: DailyFeature) -> dict:
    cardiac = cardiac_score(feature)
    hypoxia = hypoxia_score(feature)
    sleep_apnea = sleep_apnea_score(feature)
    fatigue = fatigue_score(feature)
    total = (
        cardiac * 0.35
        + hypoxia * 0.25
        + sleep_apnea * 0.25
        + fatigue * 0.15
    )
    return {
        "cardiac": round(cardiac, 1),
        "hypoxia": round(hypoxia, 1),
        "sleep_apnea": round(sleep_apnea, 1),
        "fatigue": round(fatigue, 1),
        "composite": round(total, 1),
        "severity": severity_label(total),
    }
