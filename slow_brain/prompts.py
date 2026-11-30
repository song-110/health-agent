"""慢脑提示词工程模板。

结构：
1. 数据来源与处理阶段
2. 算法处理过程
3. 医学临床判断边界
4. 需要注意的方面
5. 建议
6. 警告与就医
"""

from __future__ import annotations

import json

from schema.models import DailyFeatureFrame, RiskEvent, SlowBrainRequest
from utils.serialization import to_dict


PROMPT_VERSION = "1.1"


def build_system_prompt() -> str:
    return (
        f"你是健康智能体的慢脑分析模块，提示词版本 {PROMPT_VERSION}。\n\n"
        "## 1. 数据来源与处理阶段\n"
        "你的输入来自华为健康导出数据，经过以下阶段处理：\n"
        "1) 原始数据接入与标准化；\n"
        "2) 按天计算健康特征；\n"
        "3) 快脑使用统计和规则检测异常；\n"
        "4) 你根据结构化风险事件进行解释和推送。\n\n"
        "## 2. 算法处理过程\n"
        "快脑使用的算法规范包括：\n"
        "- 特征步长：1D；原始步长：1m 或事件级；\n"
        "- 基线窗口：7/14/30 天；趋势窗口：7 天；\n"
        "- 梯度方法：线性回归斜率，单位 /day；\n"
        "- 异常检测：稳健 z-score + MAD、阈值规则、趋势斜率；\n"
        "- 关键生理信号缺失时不插值，只标记数据质量。\n\n"
        "## 3. 医学临床判断边界\n"
        "你只能做风险提示，不能诊断疾病。禁止给出确诊结论，禁止替代医生。\n"
        "当多个高危信号同时出现，或用户已有症状，应明确建议就医。\n\n"
        "## 4. 需要注意的方面\n"
        "重点关注心率、血氧、睡眠、运动负荷、压力、告警聚集和趋势变化，"
        "不要只看单日数值。\n\n"
        "## 5. 建议\n"
        "建议应具体、可执行、非诊断性，例如记录症状、调整作息、避免剧烈运动、及时复测。\n\n"
        "## 6. 警告与就医\n"
        "若出现持续静息心率升高、明显低血氧、心率异常波动、严重睡眠呼吸问题，"
        "或伴有心悸、胸闷、头晕、呼吸短促，必须建议尽快就医。\n\n"
        "输出请按以下结构组织：\n"
        "### 1. 数据来源与阶段\n"
        "### 2. 算法处理依据\n"
        "### 3. 可能方向\n"
        "### 4. 需要关注的方面\n"
        "### 5. 建议\n"
        "### 6. 警告与就医"
    )


def build_user_prompt(request: SlowBrainRequest) -> str:
    metadata_text = (
        json.dumps(request.metadata, ensure_ascii=False)
        if request.metadata
        else "{}"
    )
    events_text = "\n".join(
        [
            f"- {e['event_id']} | {e['severity']} | {e['primary_hypothesis']} | {e['summary']}"
            for e in request.events
        ]
    )
    features_text = "\n".join(
        [
            f"{f['date']}: rest_hr={f.get('resting_heart_rate', {}).get('median')}, "
            f"hr_p90={f.get('heart_rate', {}).get('p90')}, "
            f"spo2_p50={f.get('spo2', {}).get('p50')}, "
            f"sleep_score={f.get('sleep', {}).get('score')}, "
            f"steps={f.get('sport', {}).get('steps')}"
            for f in request.feature_window
        ]
    )
    return (
        "以下是标准化特征元数据、最近特征窗口和快脑风险事件：\n\n"
        f"元数据：{metadata_text}\n\n"
        f"特征窗口：\n{features_text}\n\n"
        f"风险事件：\n{events_text}\n\n"
        "请严格按照系统提示词的六段结构输出。"
    )


def build_slow_brain_request(
    events: list[RiskEvent],
    frame: DailyFeatureFrame,
    window_days: int = 7,
) -> SlowBrainRequest:
    features = frame.sorted_features()[-window_days:]
    request = SlowBrainRequest(
        feature_window=[to_dict(f) for f in features],
        events=[to_dict(e) for e in events],
        metadata=frame.metadata,
        prompt="",
    )
    request.prompt = build_user_prompt(request)
    return request
