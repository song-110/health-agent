"""可选图表输出，使用 matplotlib。"""

from __future__ import annotations

from pathlib import Path

from schema.models import DailyFeatureFrame


def plot_daily_features(frame: DailyFeatureFrame, output_path: str | Path) -> Path:
    try:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError as exc:
        raise RuntimeError("matplotlib 未安装，无法生成图表") from exc

    features = frame.sorted_features()
    dates = [f.date for f in features]
    steps = [f.sport.steps for f in features]
    hr90 = [f.heart_rate.p90 if f.heart_rate.p90 is not None else float("nan") for f in features]
    rest = [f.resting_heart_rate.median if f.resting_heart_rate.median is not None else float("nan") for f in features]
    sleep = [f.sleep.score if f.sleep.score is not None else float("nan") for f in features]

    fig, axes = plt.subplots(3, 1, figsize=(14, 9), sharex=True)
    axes[0].bar(dates, steps, color="#7fb3d5", label="steps")
    axes[0].legend()
    axes[1].plot(dates, hr90, color="#c0392b", label="hr_p90")
    axes[1].plot(dates, rest, color="#e67e22", label="rest_hr")
    axes[1].legend()
    axes[2].plot(dates, sleep, color="#1e8449", label="sleep_score")
    axes[2].legend()
    for ax in axes:
        ax.tick_params(axis="x", rotation=45)
    fig.tight_layout()
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output, dpi=120)
    plt.close(fig)
    return output
