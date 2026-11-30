"""慢脑抽象接口和本地 Mock 实现。"""

from __future__ import annotations

import datetime as dt
from abc import ABC, abstractmethod

from schema.models import SlowBrainRequest, SlowBrainResponse

TZ = dt.timezone(dt.timedelta(hours=8))


class SlowBrainError(RuntimeError):
    pass


class SlowBrainProvider(ABC):
    """慢脑 Provider 接口。后续可扩展 DeepSeek、通义、本地模型等。"""

    @abstractmethod
    def analyze(self, request: SlowBrainRequest) -> SlowBrainResponse:
        raise NotImplementedError


class MockSlowBrainProvider(SlowBrainProvider):
    """无 API Key 时的本地 Mock，方便离线跑通流程。"""

    def analyze(self, request: SlowBrainRequest) -> SlowBrainResponse:
        event_count = len(request.events)
        content = (
            "Mock 慢脑分析：当前无外部模型调用。\n"
            f"快脑生成 {event_count} 个风险事件。"
            "请配置 SILICONFLOW_API_KEY 后获得正式解释和推送文案。"
        )
        return SlowBrainResponse(
            content=content,
            model="mock",
            raw={"mode": "mock"},
            generated_at=dt.datetime.now(tz=TZ).isoformat(),
        )
