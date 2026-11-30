"""动态 CSV 数据源。

支持后台定时扫描 CSV，适合外部系统持续写入健康特征。
"""

from __future__ import annotations

import csv
import datetime as dt
from pathlib import Path
from typing import Optional

from config.settings import FeatureConfig
from features.gradients import attach_gradients
from ingest.base import HealthDataSource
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

TZ = dt.timezone(dt.timedelta(hours=8))


def _f(row: dict, key: str) -> Optional[float]:
    value = row.get(key)
    if value is None or str(value).strip() == "":
        return None
    try:
        return float(value)
    except ValueError:
        return None


def _i(row: dict, key: str) -> int:
    value = _f(row, key)
    return int(value) if value is not None else 0


class CSVHealthSource(HealthDataSource):
    def __init__(self, csv_path: str | Path, feature_config: FeatureConfig | None = None):
        self.csv_path = Path(csv_path)
        self.feature_config = feature_config or FeatureConfig()

    def load(self):
        frame = self.load_daily_features()
        from schema.models import DataEnvelope

        return DataEnvelope(
            schema_version="1.0.0",
            subject_id="dynamic_csv",
            timezone="+08:00",
            generated_at=dt.datetime.now(tz=TZ).isoformat(),
            data_source="dynamic_csv",
            data_quality=frame.metadata,
            payload=frame,
        )

    def load_daily_features(self) -> DailyFeatureFrame:
        features: list[DailyFeature] = []
        with self.csv_path.open("r", encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                date = row.get("date") or row.get("record_day")
                if not date:
                    continue
                features.append(
                    DailyFeature(
                        date=str(date).strip(),
                        heart_rate=HeartRateSummary(
                            p50=_f(row, "hr_p50"),
                            p90=_f(row, "hr_p90"),
                            max=_f(row, "hr_max"),
                            mean=_f(row, "hr_mean"),
                            sample_count=_i(row, "hr_n"),
                            coverage_ratio=round(_f(row, "hr_coverage") or 0.0, 3),
                        ),
                        resting_heart_rate=RestingHeartRateSummary(
                            median=_f(row, "rest_hr") or _f(row, "rest_hr_median"),
                            sample_count=_i(row, "rest_n"),
                        ),
                        spo2=Spo2Summary(
                            min=_f(row, "spo2_min"),
                            p10=_f(row, "spo2_p10"),
                            p50=_f(row, "spo2_p50"),
                            sample_count=_i(row, "spo2_n"),
                            coverage_ratio=round(_f(row, "spo2_coverage") or 0.0, 3),
                            below_92_count=_i(row, "spo2_below_92"),
                        ),
                        sleep=SleepSummary(
                            score=_f(row, "sleep_score"),
                            duration_h=_f(row, "sleep_duration_h"),
                            efficiency=_f(row, "sleep_efficiency"),
                            rdi=_f(row, "rdi"),
                            snore_freq=_f(row, "snore_freq"),
                            deep_part=_f(row, "deep_part"),
                            wake_count=_f(row, "wake_count"),
                            sample_count=_i(row, "sleep_n"),
                        ),
                        sport=SportSummary(
                            steps=_i(row, "steps"),
                            distance_m=_f(row, "distance") or 0.0,
                            calorie=_i(row, "calorie"),
                            minutes=_i(row, "sport_rows"),
                            sample_count=_i(row, "sport_rows"),
                        ),
                        stress=StressSummary(
                            mean=_f(row, "stress"),
                            sample_count=_i(row, "stress_n"),
                        ),
                        active_hour=ActiveHourSummary(
                            active_hours=_i(row, "active_hours"),
                            sample_count=_i(row, "active_n"),
                        ),
                        alerts=AlertSummary(
                            high=_i(row, "high_alert"),
                            low=_i(row, "low_alert"),
                        ),
                        quality=QualitySummary(
                            valid=True,
                            notes=[],
                        ),
                    )
                )
        frame = DailyFeatureFrame(
            features=features,
            metadata={
                "feature_step": self.feature_config.feature_step,
                "source": "dynamic_csv",
                "csv_path": str(self.csv_path),
                "file_mtime": dt.datetime.fromtimestamp(self.csv_path.stat().st_mtime, tz=TZ).isoformat(),
                "total_days": len(features),
            },
        )
        attach_gradients(frame, self.feature_config)
        return frame
