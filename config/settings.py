"""项目配置加载。

优先级：
1. 环境变量
2. config/settings.json
3. 默认值
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class FeatureConfig:
    feature_step: str = "1D"
    raw_step: str = "1m"
    baseline_windows_days: tuple = (7, 14, 30)
    trend_window_days: int = 7
    min_days_for_trend: int = 5
    min_hr_samples_per_day: int = 60
    min_spo2_samples_per_day: int = 5
    min_valid_sleep_hours: float = 4.0
    z_score_threshold: float = 2.5
    spo2_low_threshold: float = 92.0
    rdi_high_threshold: float = 15.0
    sleep_score_low_threshold: float = 50.0
    high_alert_cluster_threshold: int = 3
    min_event_severity: str = "medium"


@dataclass
class Settings:
    data_root: str = r"C:\HUAWEI_HEALTH_20260723213037"
    output_dir: str = "output"
    dynamic_csv_path: str = ""
    slow_brain_mode: str = "auto"
    siliconflow_base_url: str = "https://api.siliconflow.cn/v1"
    siliconflow_model: str = "deepseek-ai/DeepSeek-V3.2"
    siliconflow_api_key: str = ""
    feature: FeatureConfig = field(default_factory=FeatureConfig)


def _load_json_config(path: Path) -> dict:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def load_settings() -> Settings:
    config_path = Path(__file__).with_name("settings.json")
    raw = _load_json_config(config_path)
    feature_raw = raw.get("feature", {})
    feature = FeatureConfig(**feature_raw)
    settings = Settings(
        data_root=raw.get("data_root", Settings.data_root),
        output_dir=raw.get("output_dir", Settings.output_dir),
        slow_brain_mode=raw.get("slow_brain_mode", Settings.slow_brain_mode),
        siliconflow_base_url=raw.get("siliconflow_base_url", Settings.siliconflow_base_url),
        siliconflow_model=raw.get("siliconflow_model", Settings.siliconflow_model),
        siliconflow_api_key=raw.get("siliconflow_api_key", Settings.siliconflow_api_key),
        feature=feature,
    )
    settings.data_root = os.getenv("HEALTH_DATA_ROOT", settings.data_root)
    settings.output_dir = os.getenv("HEALTH_OUTPUT_DIR", settings.output_dir)
    settings.siliconflow_api_key = os.getenv("SILICONFLOW_API_KEY", settings.siliconflow_api_key)
    settings.siliconflow_model = os.getenv("SILICONFLOW_MODEL", settings.siliconflow_model)
    settings.siliconflow_base_url = os.getenv("SILICONFLOW_BASE_URL", settings.siliconflow_base_url)
    return settings
