"""动态异常报告生成器。

将同一天/同一时间窗内的多个动态告警合并成一份可推送的异常报告。
"""

from __future__ import annotations

import datetime as dt
import hashlib
from collections import defaultdict

from schema.models import DynamicAlert, DynamicReport

TZ = dt.timezone(dt.timedelta(hours=8))
SEVERITY_RANK = {"low": 1, "medium": 2, "high": 3, "critical": 4}

DIMENSION_TEXT = {
    "cardiac": "心脏负荷/心律失常",
    "hypoxia": "低氧/呼吸循环",
    "sleep_apnea": "睡眠呼吸暂停",
    "sleep": "睡眠恢复不足",
    "fatigue": "自主神经疲劳/过劳",
}


def _now() -> str:
    return dt.datetime.now(tz=TZ).isoformat()


def generate_reports(alerts: list[DynamicAlert]) -> list[DynamicReport]:
    grouped: dict[str, list[DynamicAlert]] = defaultdict(list)
    for alert in alerts:
        grouped[alert.window_end].append(alert)

    reports: list[DynamicReport] = []
    for date, day_alerts in sorted(grouped.items()):
        severity = max(day_alerts, key=lambda a: SEVERITY_RANK.get(a.severity, 0)).severity
        dimensions = sorted({a.dimensions[0] for a in day_alerts if a.dimensions})
        window_start = min(a.window_start for a in day_alerts)
        indicators = [
            {
                "indicator": a.indicator,
                "value": a.value,
                "threshold": a.threshold,
                "severity": a.severity,
                "window_days": a.window_days,
                "basis": a.basis,
                "message": a.message,
            }
            for a in sorted(day_alerts, key=lambda x: SEVERITY_RANK.get(x.severity, 0), reverse=True)
        ]
        digest = hashlib.md5(f"report:{date}:{window_start}".encode("utf-8")).hexdigest()[:12]
        dimension_text = "、".join(DIMENSION_TEXT.get(d, d) for d in dimensions) or "待确认"
        risk_analysis = (
            f"{date}（{window_start} 至 {date}）发现 {len(day_alerts)} 项异常，"
            f"涉及 {dimension_text}，最高风险等级为 {severity}。"
        )
        if severity == "critical":
            suggestion = "建议尽快就医，并携带近7天健康记录供医生参考。"
        elif severity == "high":
            suggestion = "建议短期持续观察，避免剧烈运动，并尽快完成医疗评估。"
        else:
            suggestion = "建议调整作息和运动负荷，继续观察3-7天。"
        reports.append(
            DynamicReport(
                report_id=f"REPORT-{date}-{digest.upper()}",
                generated_at=_now(),
                date=date,
                window_start=window_start,
                window_end=date,
                severity=severity,
                alert_count=len(day_alerts),
                dimensions=dimensions,
                indicators=indicators,
                risk_analysis=risk_analysis,
                suggestion=suggestion,
            )
        )
    return reports
