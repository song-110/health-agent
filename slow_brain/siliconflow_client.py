"""硅基流动 API 客户端。

独立文件，方便替换为 DeepSeek、通义、本地 Ollama 等 Provider。
"""

from __future__ import annotations

import datetime as dt
import json
import logging
import time
import urllib.error
import urllib.request

from slow_brain.base import SlowBrainError, SlowBrainProvider
from slow_brain.prompts import build_system_prompt
from schema.models import SlowBrainRequest, SlowBrainResponse

TZ = dt.timezone(dt.timedelta(hours=8))
logger = logging.getLogger(__name__)


class SiliconFlowClient(SlowBrainProvider):
    def __init__(
        self,
        api_key: str,
        base_url: str = "https://api.siliconflow.cn/v1",
        model: str = "deepseek-ai/DeepSeek-V3.2",
        timeout: int = 60,
        max_retries: int = 3,
    ):
        if not api_key:
            raise SlowBrainError("缺少 SILICONFLOW_API_KEY")
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout
        self.max_retries = max_retries

    def analyze(self, request: SlowBrainRequest) -> SlowBrainResponse:
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": build_system_prompt()},
                {"role": "user", "content": request.prompt},
            ],
            "temperature": 0.2,
        }
        url = f"{self.base_url}/chat/completions"
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        last_error: Exception | None = None
        for attempt in range(self.max_retries):
            try:
                req = urllib.request.Request(url, data=body, headers=headers, method="POST")
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    raw = json.loads(resp.read().decode("utf-8"))
                content = raw["choices"][0]["message"]["content"]
                return SlowBrainResponse(
                    content=content,
                    model=self.model,
                    raw=raw,
                    generated_at=dt.datetime.now(tz=TZ).isoformat(),
                )
            except (urllib.error.URLError, KeyError, json.JSONDecodeError) as exc:
                last_error = exc
                logger.warning("SiliconFlow request failed attempt %s: %s", attempt + 1, exc)
                time.sleep(2 ** attempt)
        raise SlowBrainError(f"SiliconFlow request failed: {last_error}")
