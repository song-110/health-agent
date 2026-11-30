"""后台定时分析调度器。"""

from __future__ import annotations

import datetime as dt
import logging
import os
import threading
from typing import Callable

from backend.push_store import PushStore
from backend.state import BackendState
from config.settings import Settings
from fast_brain.engine import FastBrainEngine
from ingest.csv_source import CSVHealthSource
from ingest.huawei_health import HuaweiHealthSource
from medical.dynamic_monitor import evaluate_dynamic
from medical.dynamic_report import generate_reports
from medical.scoring import composite_score
from slow_brain.base import SlowBrainProvider
from slow_brain.prompts import build_slow_brain_request
from storage.json_store import JsonStore
from utils.log_store import LogStore

logger = logging.getLogger(__name__)


class AnalysisScheduler(threading.Thread):
    def __init__(
        self,
        settings: Settings,
        state: BackendState,
        push_store: PushStore,
        log_store: LogStore,
        slow_brain: SlowBrainProvider,
        interval_seconds: int = 60,
        demo_streamer=None,
    ):
        super().__init__(daemon=True)
        self.settings = settings
        self.state = state
        self.push_store = push_store
        self.log_store = log_store
        self.slow_brain = slow_brain
        self.interval_seconds = max(5, interval_seconds)
        self.demo_streamer = demo_streamer
        self.stop_event = threading.Event()
        self.store = JsonStore(settings.output_dir)
        self.seen_events: set[str] = set()
        self.seen_alerts: set[str] = set()
        self.seen_reports: set[str] = set()

    def run(self) -> None:
        while not self.stop_event.is_set():
            try:
                self.run_analysis()
            except Exception as exc:
                logger.exception("后台分析失败: %s", exc)
                self.log_store.append(f"后台分析失败: {exc}", "ERROR", "scheduler")
            self.stop_event.wait(self.interval_seconds)

    def stop(self) -> None:
        self.stop_event.set()

    def run_analysis(self) -> None:
        if self.demo_streamer is not None:
            self.demo_streamer.tick()
        csv_path = getattr(self.settings, "dynamic_csv_path", None)
        if csv_path and os.path.exists(csv_path):
            source = CSVHealthSource(csv_path, self.settings.feature)
            envelope = source.load()
            csv_mtime = envelope.data_quality.get("file_mtime")
        else:
            source = HuaweiHealthSource(self.settings.data_root, self.settings.feature)
            envelope = source.load()
            csv_mtime = None

        frame = envelope.payload
        for feature in frame.sorted_features():
            feature.risk_scores = composite_score(feature)

        engine = FastBrainEngine(self.settings.feature)
        events = engine.run(frame)
        alerts = evaluate_dynamic(frame, self.settings.feature)
        reports = generate_reports(alerts)
        self.store.save_envelope(envelope)
        self.store.save_events(events)

        new_events = [event for event in events if event.event_id not in self.seen_events]
        self.seen_events.update(event.event_id for event in events)

        for event in new_events:
            if event.severity in ("high", "critical"):
                self.push_store.append(
                    title=f"健康风险提醒：{event.primary_hypothesis}",
                    content=event.summary,
                    severity=event.severity,
                )

        new_alerts = [alert for alert in alerts if alert.alert_id not in self.seen_alerts]
        self.seen_alerts.update(alert.alert_id for alert in alerts)
        for alert in new_alerts:
            if alert.severity in ("medium", "high", "critical"):
                self.push_store.append(
                    title=f"动态监测：{alert.indicator}",
                    content=alert.message,
                    severity=alert.severity,
                )

        new_reports = [report for report in reports if report.report_id not in self.seen_reports]
        self.seen_reports.update(report.report_id for report in reports)
        for report in new_reports:
            if report.severity in ("medium", "high", "critical"):
                self.push_store.append(
                    title=f"动态异常报告：{report.date}",
                    content=f"{report.risk_analysis} {report.suggestion}",
                    severity=report.severity,
                )

        slow_result = None
        if new_events and getattr(self.settings, "slow_brain_mode", "mock") != "mock":
            request = build_slow_brain_request(new_events[:5], frame)
            try:
                slow_result = self.slow_brain.analyze(request)
                self.store.save_slow_brain(slow_result)
                self.log_store.append("慢脑分析完成", "INFO", "scheduler")
            except Exception as exc:
                self.log_store.append(f"慢脑分析失败: {exc}", "ERROR", "scheduler")

        self.state.update(
            frame=frame,
            events=events,
            alerts=alerts,
            reports=reports,
            slow_brain=slow_result,
            csv_mtime=csv_mtime,
        )
        self.log_store.append(
            f"动态分析完成：features={len(frame.features)} events={len(events)} alerts={len(alerts)} reports={len(reports)}",
            "INFO",
            "scheduler",
        )
        logger.info("动态分析完成：features=%s events=%s alerts=%s reports=%s", len(frame.features), len(events), len(alerts), len(reports))
