"""JSON 文件存储实现。"""

from __future__ import annotations

from pathlib import Path

from schema.models import DataEnvelope, RiskEvent, SlowBrainResponse
from storage.base import HealthStore
from utils.serialization import save_json


class JsonStore(HealthStore):
    def __init__(self, output_dir: str | Path):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def save_envelope(self, envelope: DataEnvelope) -> Path:
        return save_json(self.output_dir / "normalized_health_data.json", envelope)

    def save_events(self, events: list[RiskEvent]) -> Path:
        return save_json(self.output_dir / "risk_events.json", events)

    def save_slow_brain(self, response: SlowBrainResponse) -> Path:
        return save_json(self.output_dir / "slow_brain_result.json", response)
