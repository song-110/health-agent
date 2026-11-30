"""标准化的序列化工具，统一处理 dataclass、datetime 和 JSON 输出。"""

from __future__ import annotations

import dataclasses
import datetime as dt
import json
from pathlib import Path
from typing import Any


def to_dict(value: Any) -> Any:
    """递归地把 dataclass / datetime 转成可 JSON 序列化的对象。"""
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return {f.name: to_dict(getattr(value, f.name)) for f in dataclasses.fields(value)}
    if isinstance(value, (list, tuple)):
        return [to_dict(item) for item in value]
    if isinstance(value, dict):
        return {str(k): to_dict(v) for k, v in value.items()}
    if isinstance(value, (dt.datetime, dt.date, dt.time)):
        return value.isoformat()
    return value


def save_json(path: str | Path, payload: Any, indent: int = 2) -> Path:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(to_dict(payload), ensure_ascii=False, indent=indent), encoding="utf-8")
    return target
