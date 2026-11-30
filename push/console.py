"""控制台推送，便于调试；后续可扩展企业微信、Telegram、App Push。"""

from __future__ import annotations

from push.base import Notifier
from schema.models import SlowBrainResponse


class ConsoleNotifier(Notifier):
    def notify(self, response: SlowBrainResponse) -> None:
        print("\n===== 健康提醒 =====")
        print(response.content)
        print("====================\n")

    def info(self, message: str) -> None:
        print(message)
