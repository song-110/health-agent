"""数据源抽象接口。"""

from __future__ import annotations

from abc import ABC, abstractmethod

from schema.models import DataEnvelope


class HealthDataSource(ABC):
    """所有数据源统一实现该接口，便于后续接入 Apple Health、Garmin、CSV 等。"""

    @abstractmethod
    def load(self) -> DataEnvelope:
        raise NotImplementedError
