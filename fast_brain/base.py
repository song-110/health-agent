"""快脑抽象接口。"""

from __future__ import annotations

from abc import ABC, abstractmethod

from schema.models import AnomalySignal, DailyFeatureFrame, RiskEvent


class AnomalyDetector(ABC):
    """异常检测器接口，可扩展统计、规则、ML 等不同检测器。"""

    @abstractmethod
    def detect(self, frame: DailyFeatureFrame, index: int) -> list[AnomalySignal]:
        raise NotImplementedError


class RiskEngine(ABC):
    """风险引擎接口。"""

    @abstractmethod
    def run(self, frame: DailyFeatureFrame) -> list[RiskEvent]:
        raise NotImplementedError
