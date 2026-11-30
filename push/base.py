"""推送接口。"""

from __future__ import annotations

from abc import ABC, abstractmethod

from schema.models import SlowBrainResponse


class Notifier(ABC):
    @abstractmethod
    def notify(self, response: SlowBrainResponse) -> None:
        raise NotImplementedError

    @abstractmethod
    def info(self, message: str) -> None:
        raise NotImplementedError
