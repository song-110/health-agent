"""从原始健康数据计算标准化的日特征。"""

from __future__ import annotations

import math
from collections import defaultdict
from typing import Any

from config.settings import FeatureConfig
from features.gradients import attach_gradients
from schema.models import (
    ActiveHourSummary,
    AlertSummary,
    DailyFeature,
    DailyFeatureFrame,
    HeartRateSummary,
    QualitySummary,
    RestingHeartRateSummary,
    SleepSummary,
    Spo2Summary,
    SportSummary,
    StressSummary,
)


def percentile(sorted_values: list[float], p: float) -> float:
    if not sorted_values:
        return float("nan")
    if len(sorted_values) == 1:
        return sorted_values[0]
    k = (len(sorted_values) - 1) * p / 100.0
    lower = math.floor(k)
    upper = math.ceil(k)
    if lower == upper:
        return sorted_values[int(k)]
    frac = k - lower
    return sorted_values[lower] + (sorted_values[upper] - sorted_values[lower]) * frac


def _safe_mean(values: list[float]) -> float | None:
    return round(sum(values) / len(values), 2) if values else None


def _safe_median(sorted_values: list[float]) -> float | None:
    if not sorted_values:
        return None
    mid = len(sorted_values) // 2
    if len(sorted_values) % 2 == 1:
        return round(sorted_values[mid], 2)
    return round((sorted_values[mid - 1] + sorted_values[mid]) / 2, 2)


def build_daily_features(
    hr: dict[str, list[float]],
    rest: dict[str, list[float]],
    spo2: dict[str, list[float]],
    sleep: dict[str, list[dict]],
    sport: dict[str, list[dict]],
    stress: dict[str, list[float]],
    active_hours: dict[str, list[int]],
    alerts: dict[str, dict[str, int]],
    config: FeatureConfig,
) -> DailyFeatureFrame:
    dates = sorted(set(hr) | set(rest) | set(spo2) | set(sleep) | set(sport) | set(stress) | set(active_hours) | set(alerts))
    features = []

    for date in dates:
        hr_sorted = sorted(hr.get(date, []))
        spo2_sorted = sorted(spo2.get(date, []))
        rest_sorted = sorted(rest.get(date, []))
        sleep_records = sleep.get(date, [])
        sport_records = sport.get(date, [])
        stress_vals = stress.get(date, [])
        active_vals = active_hours.get(date, [])
        alert = alerts.get(date, {"high": 0, "low": 0})

        hr_cov = round(min(1.0, len(hr_sorted) / 1440.0), 3)
        spo2_cov = round(min(1.0, len(spo2_sorted) / 1440.0), 3)

        sleep_ok = bool(sleep_records)
        sport_ok = bool(sport_records)

        valid_sleep = [r for r in sleep_records if 1 <= float(r.get("score") or 0) <= 100]
        durations = [r["duration_h"] for r in valid_sleep if r.get("duration_h")]

        def mean_of(field_name: str, maximum: float = 100.0) -> float | None:
            vals = [float(r[field_name]) for r in valid_sleep if 0 <= float(r.get(field_name) or 0) <= maximum]
            return _safe_mean(vals)

        sleep_summary = SleepSummary(
            score=_safe_mean([float(r["score"]) for r in valid_sleep]) if valid_sleep else None,
            duration_h=round(max(durations), 2) if durations else None,
            efficiency=mean_of("efficiency"),
            rdi=mean_of("rdi"),
            snore_freq=mean_of("snore_freq"),
            deep_part=mean_of("deep_part"),
            wake_count=mean_of("wake_count"),
            sample_count=len(valid_sleep),
        )

        sport_summary = SportSummary(
            steps=sum(int(r.get("steps") or 0) for r in sport_records),
            distance_m=round(sum(float(r.get("distance") or 0) for r in sport_records), 2),
            calorie=sum(int(r.get("calorie") or 0) for r in sport_records),
            minutes=len(sport_records),
            sample_count=len(sport_records),
        )

        notes = []
        if len(hr_sorted) < config.min_hr_samples_per_day:
            notes.append("heart_rate_low_coverage")
        if len(spo2_sorted) < config.min_spo2_samples_per_day:
            notes.append("spo2_low_coverage")
        if not sleep_ok:
            notes.append("sleep_missing")
        if not sport_ok:
            notes.append("sport_missing")

        missing_ratio = round(
            1.0 - (hr_cov + spo2_cov + int(sleep_ok) + int(sport_ok)) / 4.0,
            3,
        )

        features.append(
            DailyFeature(
                date=date,
                heart_rate=HeartRateSummary(
                    p50=round(percentile(hr_sorted, 50), 1) if hr_sorted else None,
                    p90=round(percentile(hr_sorted, 90), 1) if hr_sorted else None,
                    max=round(max(hr_sorted), 1) if hr_sorted else None,
                    mean=round(sum(hr_sorted) / len(hr_sorted), 1) if hr_sorted else None,
                    sample_count=len(hr_sorted),
                    coverage_ratio=hr_cov,
                ),
                resting_heart_rate=RestingHeartRateSummary(
                    median=_safe_median(rest_sorted),
                    sample_count=len(rest_sorted),
                ),
                spo2=Spo2Summary(
                    min=round(min(spo2_sorted), 1) if spo2_sorted else None,
                    p10=round(percentile(spo2_sorted, 10), 1) if spo2_sorted else None,
                    p50=round(percentile(spo2_sorted, 50), 1) if spo2_sorted else None,
                    sample_count=len(spo2_sorted),
                    coverage_ratio=spo2_cov,
                    below_92_count=sum(1 for v in spo2_sorted if v < 92),
                ),
                sleep=sleep_summary,
                sport=sport_summary,
                stress=StressSummary(mean=_safe_mean(stress_vals), sample_count=len(stress_vals)),
                active_hour=ActiveHourSummary(
                    active_hours=sum(1 for v in active_vals if v > 0),
                    sample_count=len(active_vals),
                ),
                alerts=AlertSummary(high=int(alert.get("high", 0)), low=int(alert.get("low", 0))),
                quality=QualitySummary(
                    valid=bool(hr_sorted or sleep_ok or sport_ok),
                    missing_ratio=missing_ratio,
                    notes=notes,
                ),
            )
        )

    frame = DailyFeatureFrame(
        features=features,
        metadata={
            "feature_step": config.feature_step,
            "raw_step": config.raw_step,
            "total_days": len(features),
            "start_date": dates[0] if dates else None,
            "end_date": dates[-1] if dates else None,
        },
    )
    attach_gradients(frame, config)
    return frame
