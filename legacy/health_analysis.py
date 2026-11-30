# -*- coding: utf-8 -*-
r"""
华为健康导出数据分析脚本

功能：
1. 从解压目录读取健康明细 JSON、睡眠序列 JSON、分钟运动 JSON
2. 按天聚合心率、睡眠、步数、运动量、告警次数
3. 输出 CSV
4. 生成“全周期总览 + 2026-01 候选窗口放大”图

运行：
    C:\Users\Lenovo\miniconda3\python.exe health_analysis.py
"""

import csv
import datetime
import glob
import json
import math
import os
from collections import Counter, defaultdict


# 修改成你的实际解压目录和输出路径即可
ROOT = r"C:\HUAWEI_HEALTH_20260723213037"
OUT_CSV = os.path.join(os.path.dirname(os.path.abspath(__file__)), "health_daily.csv")
OUT_PNG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "health_analysis.png")

TZ = datetime.timezone(datetime.timedelta(hours=8))


def day_str(ms):
    if ms is None:
        return None
    return datetime.datetime.fromtimestamp(ms / 1000.0, tz=TZ).strftime("%Y-%m-%d")


def parse_num(value):
    if value is None:
        return None
    s = str(value).strip()
    if not s:
        return None
    try:
        return float(s)
    except Exception:
        pass
    try:
        obj = json.loads(s)
        if isinstance(obj, dict):
            for key in ("bpm", "restBpm", "value"):
                if key in obj and isinstance(obj[key], (int, float, str)):
                    try:
                        return float(obj[key])
                    except Exception:
                        pass
    except Exception:
        pass
    return None


def build_daily_rows(root):
    hr = defaultdict(list)
    rest = defaultdict(list)
    alerts = defaultdict(Counter)
    sleep = defaultdict(list)
    sport = defaultdict(lambda: {"rows": 0, "steps": 0, "distance": 0.0, "calorie": 0, "floor": 0})

    health_dir = os.path.join(root, "Health detail data & description")
    for path in glob.glob(os.path.join(health_dir, "*.json")):
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        for rec in data:
            for sp in rec.get("samplePoints") or []:
                key = sp.get("key")
                st = sp.get("startTime")
                if not key or st is None:
                    continue
                d = day_str(st)
                if key in ("DYNAMIC_HEART_RATE", "DATA_POINT_DYNAMIC_HEARTRATE"):
                    v = parse_num(sp.get("value"))
                    if v is not None:
                        hr[d].append(v)
                elif key in ("RESTING_HEART_RATE", "DATA_POINT_NEW_REST_HEARTRATE"):
                    v = parse_num(sp.get("value"))
                    if v is not None:
                        rest[d].append(v)
                elif key in ("HEART_RATE_RISE_ALARM", "HIGH_HEART_RATE"):
                    alerts[d]["high"] += 1
                elif key in ("BRADYCARDIA_ALARM", "LOW_HEART_RATE"):
                    alerts[d]["low"] += 1

    sample_dir = os.path.join(root, "Sample sequence data & description")
    for path in glob.glob(os.path.join(sample_dir, "*.json")):
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        for rec in data:
            st = rec.get("startTime")
            et = rec.get("endTime")
            if st is None:
                continue
            try:
                summary = json.loads(rec.get("summaryData") or "{}")
            except Exception:
                summary = {}
            score = float(summary.get("sleepScore") or 0)
            if 1 <= score <= 100:
                d = day_str(st)
                sleep[d].append({
                    "score": score,
                    "dur_h": (et - st) / 3600000.0 if et else None,
                })

    sport_path = os.path.join(root, "Sport per minute merged data & description", "sport per minute merged data.json")
    with open(sport_path, "r", encoding="utf-8") as f:
        sport_data = json.load(f)
    for day_rec in sport_data:
        for row in day_rec.get("sportDataUserData") or []:
            st = row.get("startTime")
            if st is None:
                continue
            d = day_str(st)
            sport[d]["rows"] += 1
            for basic in row.get("sportBasicInfos") or []:
                sport[d]["steps"] += int(basic.get("steps") or 0)
                sport[d]["distance"] += float(basic.get("distance") or 0)
                sport[d]["calorie"] += int(basic.get("calorie") or 0)
                sport[d]["floor"] += int(basic.get("floor") or 0)

    dates = sorted(set(hr) | set(rest) | set(sleep) | set(sport) | set(alerts))
    rows = []
    for d in dates:
        h = hr.get(d, [])
        rs = rest.get(d, [])
        sl = sleep.get(d, [])
        sp = sport.get(d, {})

        def quant(vals, q):
            if len(vals) < 5:
                return None
            return sorted(vals)[int(len(vals) * q / 100)]

        valid_scores = [x["score"] for x in sl]
        durations = [x["dur_h"] for x in sl if x.get("dur_h")]
        rows.append({
            "date": d,
            "hr_n": len(h),
            "hr_p90": round(quant(h, 90), 1) if h and len(h) >= 5 else None,
            "hr_max": round(max(h), 1) if h else None,
            "rest_median": round(sorted(rs)[len(rs) // 2], 1) if rs else None,
            "sleep_score": round(sum(valid_scores) / len(valid_scores), 1) if valid_scores else None,
            "sleep_dur_h": round(max(durations), 2) if durations else None,
            "steps": sp.get("steps", 0),
            "sport_rows": sp.get("rows", 0),
            "distance": round(sp.get("distance", 0.0), 1),
            "calorie": sp.get("calorie", 0),
            "high_alert": alerts[d].get("high", 0),
            "low_alert": alerts[d].get("low", 0),
        })
    return rows


def save_csv(rows, path):
    fields = [
        "date", "hr_n", "hr_p90", "hr_max", "rest_median",
        "sleep_score", "sleep_dur_h", "steps", "sport_rows",
        "distance", "calorie", "high_alert", "low_alert",
    ]
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def plot_daily(rows, path):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        import matplotlib.dates as mdates
    except ImportError:
        raise SystemExit("缺少 matplotlib，请先运行：pip install matplotlib")

    plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei"]
    plt.rcParams["axes.unicode_minus"] = False

    dates = [datetime.datetime.strptime(r["date"], "%Y-%m-%d") for r in rows]

    def col(name):
        return [float(r[name]) if r[name] is not None else float("nan") for r in rows]

    steps = col("steps")
    hr90 = col("hr_p90")
    rest = col("rest_median")
    sleep_score = col("sleep_score")
    sleep_dur = col("sleep_dur_h")
    alerts = col("high_alert")

    def rolling(vals, w=14, minp=7):
        out = []
        for i in range(len(vals)):
            win = [v for v in vals[max(0, i - w + 1): i + 1] if v == v]
            out.append(sum(win) / len(win) if len(win) >= minp else float("nan"))
        return out

    fig, axes = plt.subplots(2, 2, figsize=(16, 10), gridspec_kw={"hspace": 0.30, "wspace": 0.18})
    fig.suptitle("华为健康数据：心率、睡眠、运动量时间线", fontsize=16, fontweight="bold")

    ax = axes[0][0]
    ax.bar(dates, steps, width=1.0, color="#7fb3d5", label="每日步数")
    ax.plot(dates, rolling(steps), color="#1f4e79", lw=2.2, label="14日滑动均值")
    ax.axvspan(datetime.datetime(2026, 1, 14), datetime.datetime(2026, 1, 18), color="#e74c3c", alpha=0.15)
    ax.set_title("全周期：每日步数", fontsize=12, fontweight="bold")
    ax.set_ylabel("步数")
    ax.legend(loc="upper left", fontsize=9)
    ax.grid(alpha=0.3)
    ax.xaxis.set_major_locator(mdates.MonthLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m"))

    ax = axes[0][1]
    ax.plot(dates, hr90, color="#c0392b", lw=1.5, label="动态心率 P90")
    ax.plot(dates, rest, color="#e67e22", lw=1.5, label="静息心率中位数")
    xd = [dates[i] for i in range(len(alerts)) if alerts[i] > 0]
    yd = [hr90[i] for i in range(len(alerts)) if alerts[i] > 0]
    ss = [alerts[i] * 22 for i in range(len(alerts)) if alerts[i] > 0]
    if xd:
        ax.scatter(xd, yd, s=ss, facecolors="none", edgecolors="#8e44ad", zorder=5, label="心率过高告警次数")
    ax.axvspan(datetime.datetime(2026, 1, 14), datetime.datetime(2026, 1, 18), color="#e74c3c", alpha=0.15)
    ax.set_title("全周期：动态心率与静息心率", fontsize=12, fontweight="bold")
    ax.set_ylabel("bpm")
    ax.legend(loc="upper left", fontsize=9)
    ax.grid(alpha=0.3)
    ax.xaxis.set_major_locator(mdates.MonthLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m"))

    lo = datetime.datetime(2026, 1, 8)
    hi = datetime.datetime(2026, 1, 23)
    mask = [lo <= d <= hi for d in dates]

    ax = axes[1][0]
    xd = [d for d, m in zip(dates, mask) if m]
    xs = [s for s, m in zip(steps, mask) if m]
    xh = [h for h, m in zip(hr90, mask) if m]
    xr = [r for r, m in zip(rest, mask) if m]
    xa = [a for a, m in zip(alerts, mask) if m]
    ax.bar(xd, xs, width=1.0, color="#7fb3d5", label="每日步数")
    ax.plot(xd, xh, color="#c0392b", lw=2.0, marker="o", ms=4, label="动态心率 P90")
    ax.plot(xd, xr, color="#e67e22", lw=1.8, marker="o", ms=4, label="静息心率中位数")
    for i, d in enumerate(xd):
        if d.date().isoformat() in ("2026-01-15", "2026-01-16") and xs[i] == xs[i]:
            ax.annotate(f"{int(xs[i]):,}", (d, xs[i]), textcoords="offset points", xytext=(0, 8),
                        ha="center", fontsize=10, fontweight="bold", color="#1f4e79")
    for i, d in enumerate(xd):
        if xa[i] > 0:
            ax.annotate(f"告警{xa[i]}", (d, xh[i]), textcoords="offset points", xytext=(0, 10),
                        ha="center", fontsize=8, color="#8e44ad")
    ax.axvspan(datetime.datetime(2026, 1, 14), datetime.datetime(2026, 1, 18), color="#e74c3c", alpha=0.15)
    ax.set_title("候选窗口放大：步数与心率", fontsize=12, fontweight="bold")
    ax.set_ylabel("步数 / bpm")
    ax.legend(loc="upper left", fontsize=9)
    ax.grid(alpha=0.3)
    ax.xaxis.set_major_locator(mdates.DayLocator(interval=1))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%m-%d"))
    ax.set_xlim(lo, hi)

    ax = axes[1][1]
    xd = [d for d, m in zip(dates, mask) if m]
    ys = [s for s, m in zip(sleep_dur, mask) if m]
    yc = [c for c, m in zip(sleep_score, mask) if m]
    ax.bar(xd, ys, width=1.0, color="#76d7c4", label="有效睡眠时长(h)")
    ax.plot(xd, yc, color="#1e8449", lw=2.0, marker="o", ms=4, label="睡眠评分")
    for i, d in enumerate(xd):
        if d.date().isoformat() in ("2026-01-16", "2026-01-17") and ys[i] == ys[i]:
            ax.annotate(f"{ys[i]:.1f}h", (d, ys[i]), textcoords="offset points", xytext=(0, 8),
                        ha="center", fontsize=9, fontweight="bold", color="#117a65")
        if yc[i] == yc[i]:
            ax.annotate(f"{int(yc[i])}", (d, yc[i]), textcoords="offset points", xytext=(0, -14),
                        ha="center", fontsize=8, color="#145a32")
    ax.axvspan(datetime.datetime(2026, 1, 14), datetime.datetime(2026, 1, 18), color="#e74c3c", alpha=0.15)
    ax.set_title("候选窗口放大：睡眠时长与评分", fontsize=12, fontweight="bold")
    ax.set_ylabel("小时 / 分")
    ax.legend(loc="upper left", fontsize=9)
    ax.grid(alpha=0.3)
    ax.xaxis.set_major_locator(mdates.DayLocator(interval=1))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%m-%d"))
    ax.set_xlim(lo, hi)

    plt.savefig(path, dpi=120, bbox_inches="tight")


if __name__ == "__main__":
    if not os.path.isdir(ROOT):
        raise SystemExit(f"目录不存在: {ROOT}")
    rows = build_daily_rows(ROOT)
    save_csv(rows, OUT_CSV)
    print("CSV 已生成:", OUT_CSV)
    plot_daily(rows, OUT_PNG)
    print("图片已生成:", OUT_PNG)
