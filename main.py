"""健康智能体统一入口。

运行：
    python main.py
    python main.py --slow-brain-mode mock
    python main.py --chart
"""

from __future__ import annotations

import argparse
import logging
import os

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass

from config.settings import Settings, load_settings
from backend.push_store import PushStore
from backend.scheduler import AnalysisScheduler
from backend.server import start_server
from backend.state import BackendState
from backend.demo_stream import DemoStreamer
from fast_brain.engine import FastBrainEngine
from ingest.huawei_health import HuaweiHealthSource
from push.console import ConsoleNotifier
from slow_brain.base import MockSlowBrainProvider, SlowBrainError, SlowBrainProvider
from slow_brain.prompts import build_slow_brain_request
from slow_brain.siliconflow_client import SiliconFlowClient
from storage.json_store import JsonStore
from utils.logging import configure_logging
from utils.log_store import LogStore

logger = logging.getLogger(__name__)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="健康智能体快慢脑主程序")
    parser.add_argument("--root", default=None, help="华为健康导出解压目录")
    parser.add_argument("--output", default=None, help="输出目录")
    parser.add_argument("--slow-brain-mode", choices=["auto", "mock", "siliconflow"], default=None)
    parser.add_argument("--chart", action="store_true", help="额外生成图表")
    parser.add_argument("--serve", action="store_true", help="启动动态后台服务")
    parser.add_argument("--host", default="127.0.0.1", help="后台监听地址")
    parser.add_argument("--port", type=int, default=8000, help="后台监听端口")
    parser.add_argument("--interval", type=int, default=60, help="后台分析间隔秒数")
    parser.add_argument("--csv-path", default=None, help="动态 CSV 路径")
    parser.add_argument("--demo-stream", action="store_true", help="启用录屏演示动态数据流")
    return parser.parse_args()


def build_slow_brain(settings: Settings) -> SlowBrainProvider:
    mode = settings.slow_brain_mode
    if mode == "mock":
        return MockSlowBrainProvider()
    if mode == "siliconflow":
        return SiliconFlowClient(
            api_key=settings.siliconflow_api_key,
            base_url=settings.siliconflow_base_url,
            model=settings.siliconflow_model,
        )
    if settings.siliconflow_api_key:
        return SiliconFlowClient(
            api_key=settings.siliconflow_api_key,
            base_url=settings.siliconflow_base_url,
            model=settings.siliconflow_model,
        )
    logger.warning("未配置 SILICONFLOW_API_KEY，使用 Mock 慢脑")
    return MockSlowBrainProvider()


def main() -> None:
    args = parse_args()
    settings = load_settings()
    if args.root:
        settings.data_root = args.root
    if args.output:
        settings.output_dir = args.output
    if args.slow_brain_mode:
        settings.slow_brain_mode = args.slow_brain_mode
    if args.csv_path:
        settings.dynamic_csv_path = args.csv_path

    if args.serve:
        run_backend(settings, args)
        return

    store = JsonStore(settings.output_dir)
    source = HuaweiHealthSource(settings.data_root, settings.feature)
    envelope = source.load()
    frame = envelope.payload

    store.save_envelope(envelope)
    logger.info("标准化数据已保存")

    engine = FastBrainEngine(settings.feature)
    events = engine.run(frame)
    store.save_events(events)
    logger.info("风险事件数量: %s", len(events))

    notifier = ConsoleNotifier()
    if not events:
        notifier.info("快脑未发现明显风险事件。")
    else:
        request = build_slow_brain_request(events[:5], frame)
        provider = build_slow_brain(settings)
        try:
            response = provider.analyze(request)
            store.save_slow_brain(response)
            notifier.notify(response)
        except SlowBrainError as exc:
            logger.error("慢脑分析失败: %s", exc)

    if args.chart:
        from visualization.plotter import plot_daily_features

        chart_path = os.path.join(settings.output_dir, "health_analysis.png")
        plot_daily_features(frame, chart_path)
        logger.info("图表已生成: %s", chart_path)


def run_backend(settings: Settings, args: argparse.Namespace) -> None:
    log_store = LogStore()
    configure_logging(log_store=log_store)
    state = BackendState()
    push_store = PushStore()
    demo_streamer = None
    if args.demo_stream:
        base_csv = args.csv_path or settings.dynamic_csv_path or os.path.join(settings.output_dir, "dynamic_2026_h1.csv")
        live_csv = os.path.join(settings.output_dir, "dynamic_demo_live.csv")
        demo_streamer = DemoStreamer(base_csv, live_csv)
        settings.dynamic_csv_path = live_csv
        for _ in range(3):
            demo_streamer.tick()
    slow_brain = build_slow_brain(settings)
    scheduler = AnalysisScheduler(
        settings=settings,
        state=state,
        push_store=push_store,
        log_store=log_store,
        slow_brain=slow_brain,
        interval_seconds=args.interval,
        demo_streamer=demo_streamer,
    )
    scheduler.start()
    server = start_server(
        host=args.host,
        port=args.port,
        state=state,
        push_store=push_store,
        log_store=log_store,
        scheduler=scheduler,
    )
    logger.info("后台服务启动: http://%s:%s", args.host, args.port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        scheduler.stop()
        server.server_close()


if __name__ == "__main__":
    main()
