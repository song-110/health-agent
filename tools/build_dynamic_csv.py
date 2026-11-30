# -*- coding: utf-8 -*-
"""从华为健康原始数据生成 2026 上半年完整日特征 CSV。

输出：output/dynamic_2026_h1.csv
"""

from __future__ import annotations

import csv
import datetime as dt
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from config.settings import FeatureConfig
from ingest.huawei_health import HuaweiHealthSource
from schema.models import DailyFeature

ROOT = Path(r"C:\HUAWEI_HEALTH_20260723213037")
OUT = Path(__file__).resolve().parents[1] / "output" / "dynamic_2026_h1.csv"


def feature_to_row(feature: DailyFeature) -> dict:
    return {
        "date": feature.date,
        "hr_p50": feature.heart_rate.p50,
        "hr_p90": feature.heart_rate.p90,
        "hr_max": feature.heart_rate.max,
        "hr_mean": feature.heart_rate.mean,
        "hr_n": feature.heart_rate.sample_count,
        "hr_coverage": feature.heart_rate.coverage_ratio,
        "rest_hr": feature.resting_heart_rate.median,
        "rest_n": feature.resting_heart_rate.sample_count,
        "spo2_min": feature.spo2.min,
        "spo2_p10": feature.spo2.p10,
        "spo2_p50": feature.spo2.p50,
        "spo2_n": feature.spo2.sample_count,
        "spo2_coverage": feature.spo2.coverage_ratio,
        "spo2_below_92": feature.spo2.below_92_count,
        "sleep_score": feature.sleep.score,
        "sleep_duration_h": feature.sleep.duration_h,
        "sleep_efficiency": feature.sleep.efficiency,
        "rdi": feature.sleep.rdi,
        "snore_freq": feature.sleep.snore_freq,
        "deep_part": feature.sleep.deep_part,
        "wake_count": feature.sleep.wake_count,
        "sleep_n": feature.sleep.sample_count,
        "steps": feature.sport.steps,
        "distance": feature.sport.distance_m,
        "calorie": feature.sport.calorie,
        "sport_rows": feature.sport.minutes,
        "stress": feature.stress.mean,
        "stress_n": feature.stress.sample_count,
        "active_hours": feature.active_hour.active_hours,
        "active_n": feature.active_hour.sample_count,
        "high_alert": feature.alerts.high,
        "low_alert": feature.alerts.low,
    }


def main() -> None:
    source = HuaweiHealthSource(str(ROOT), FeatureConfig())
    frame = source.load_daily_features()
    by_date = {f.date: f for f in frame.features}
    start = dt.date(2026, 1, 1)
    end = dt.date(2026, 6, 30)
    rows = []
    current = start
    while current <= end:
        date_str = current.isoformat()
        feature = by_date.get(date_str)
        if feature:
            rows.append(feature_to_row(feature))
        else:
            rows.append({"date": date_str})
        current += dt.timedelta(days=1)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    fields = [
        "date", "hr_p50", "hr_p90", "hr_max", "hr_mean", "hr_n", "hr_coverage",
        "rest_hr", "rest_n", "spo2_min", "spo2_p10", "spo2_p50", "spo2_n",
        "spo2_coverage", "spo2_below_92", "sleep_score", "sleep_duration_h",
        "sleep_efficiency", "rdi", "snore_freq", "deep_part", "wake_count",
        "sleep_n", "steps", "distance", "calorie", "sport_rows", "stress",
        "stress_n", "active_hours", "active_n", "high_alert", "low_alert",
    ]
    with OUT.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    print(f"generated {len(rows)} rows -> {OUT}")


if __name__ == "__main__":
    main()
