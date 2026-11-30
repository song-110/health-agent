"""存储接口。"""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path

from schema.models import DataEnvelope, RiskEvent, SlowBrainResponse


class HealthStore(ABC):
    @abstractmethod
    def save_envelope(self, envelope: DataEnvelope) -> Path:
        raise NotImplementedError

    @abstractmethod
    def save_events(self, events: list[RiskEvent]) -> Path:
        raise NotImplementedError

    @abstractmethod
    def save_slow_brain(self, response: SlowBrainResponse) -> Path:
        raise NotImplementedError
