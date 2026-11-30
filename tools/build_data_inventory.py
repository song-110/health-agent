# -*- coding: utf-8 -*-
"""生成华为健康导出数据的完整分类清单。

输出到 inventory/：
- 00_README.md                可读目录
- 01_file_inventory.csv       全部文件明细
- 02_category_summary.csv     分类汇总
- 03_category_summary.json    机器可读汇总
- 04_health_detail_types.csv  健康明细类型计数
- 05_sample_sequence_types.csv 采样序列类型计数
- 06_sport_types.csv           运动类型计数
- 07_xls_groups.csv            XLS 业务表分组
"""

from __future__ import annotations

import csv
import datetime as dt
import json
import os
import re
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(os.environ.get("HEALTH_DATA_ROOT", r"C:\HUAWEI_HEALTH_20260723213037"))
OUT = Path(__file__).resolve().parents[1] / "inventory"
TZ = dt.timezone(dt.timedelta(hours=8))


CATEGORY_META = {
    "Health detail data & description": {
        "key": "health_detail",
        "name": "健康明细数据",
        "desc": "心率、睡眠、血氧、压力、活动小时、告警等健康明细 JSON",
    },
    "Sample sequence data & description": {
        "key": "sample_sequence",
        "name": "采样序列数据",
        "desc": "睡眠详情等高频/事件序列数据",
    },
    "Sport per minute merged data & description": {
        "key": "sport_per_minute",
        "name": "分钟级运动数据",
        "desc": "按天合并的分钟级运动记录，包含步数、距离、热量等",
    },
    "Motion path detail data & description": {
        "key": "motion_path",
        "name": "运动轨迹数据",
        "desc": "运动轨迹、GPS、配速、心率点、运动汇总",
    },
    "SportsHealth data & desciption": {
        "key": "sportshealth_xls",
        "name": "SportsHealth 业务表",
        "desc": "账号、设备、订单、会员、运动、健康报告等 XLS 业务表",
    },
    "User route data & description": {
        "key": "user_route",
        "name": "用户轨迹数据",
        "desc": "用户轨迹数据说明与 JSON",
    },
    "User int plan data & description": {
        "key": "user_int_plan",
        "name": "智能减脂计划",
        "desc": "智能减脂计划说明与 JSON",
    },
    "User int run plan data & description": {
        "key": "user_int_run_plan",
        "name": "智能跑步计划",
        "desc": "智能跑步计划说明与 JSON",
    },
    "User run plan data & description": {
        "key": "user_run_plan",
        "name": "跑步计划",
        "desc": "跑步计划说明与 JSON",
    },
}


HEALTH_TYPE_NAMES = {
    3: "睡眠数据",
    4: "血糖",
    5: "血压",
    6: "体重",
    7: "心率",
    8: "体脂",
    9: "精细化睡眠",
    11: "压力/心情/放松",
    12: "锻炼强度",
    13: "静息心率过高告警",
    14: "静息心率过缓告警",
    16: "血氧",
    19: "低血氧提醒",
    200005: "活动小时",
    300002: "运动目标达成",
    400018: "生理周期",
    400021: "血氧",
    400022: "血氧偏低",
    500005: "睡眠检测",
    500010: "睡眠上离床",
    500021: "心率过高",
    500022: "心率过低",
    500023: "动态心率",
    500024: "静息心率",
    500026: "压力",
}


def category_key(path: Path) -> str:
    folder = path.parent.name
    meta = CATEGORY_META.get(folder)
    return meta["key"] if meta else "other"


def category_name(path: Path) -> str:
    folder = path.parent.name
    meta = CATEGORY_META.get(folder)
    return meta["name"] if meta else folder


def category_desc(path: Path) -> str:
    folder = path.parent.name
    meta = CATEGORY_META.get(folder)
    return meta["desc"] if meta else ""


def xls_group(name: str) -> str:
    lower = name.lower()
    if "field description" in lower:
        return "字段说明"
    if lower.startswith("user health daily"):
        return "健康统计"
    if lower.startswith("user"):
        return "用户/账号"
    if lower.startswith("device"):
        return "设备/服务"
    if lower.startswith("order"):
        return "订单/权益"
    if lower.startswith("member"):
        return "会员"
    if lower.startswith("health"):
        return "健康报告"
    if lower.startswith("sport"):
        return "运动统计"
    if lower.startswith("fitness"):
        return "健身"
    if lower.startswith("family"):
        return "家庭关爱"
    if lower.startswith("function"):
        return "功能权益"
    if lower.startswith("invoice"):
        return "发票"
    if lower.startswith("simplt"):
        return "减脂"
    return "其他"


def tolerant_json(path: Path):
    text = path.read_text(encoding="utf-8")
    try:
        return json.loads(text)
    except Exception:
        out = []
        i, n, in_str, esc = 0, len(text), False, False
        while i < n:
            ch = text[i]
            if in_str:
                if esc:
                    out.append(ch)
                    esc = False
                    i += 1
                    continue
                if ch == "\\":
                    out.append(ch)
                    esc = True
                    i += 1
                    continue
                if ch == '"':
                    in_str = False
                elif ch in "\r\n\t":
                    out.append({"\\n": "\\n", "\\r": "\\r", "\\t": "\\t"}[ch])
                    i += 1
                    continue
                out.append(ch)
                i += 1
                continue
            if ch == '"':
                in_str = True
            out.append(ch)
            i += 1
        clean = "".join(out)
        clean = re.sub(r'(?<=[{,])\s*(-?\d+(?:\.\d+)?)\s*:', r'"\1":', clean)
        return json.loads(clean)


def record_count(path: Path) -> int | None:
    if path.suffix.lower() != ".json" or path.stat().st_size <= 2:
        return 0
    try:
        data = tolerant_json(path)
    except Exception:
        return None
    if not isinstance(data, list):
        return None
    if path.name.startswith("sport per minute merged data"):
        return sum(len(day.get("sportDataUserData") or []) for day in data)
    return len(data)


def subcategory(path: Path) -> str:
    name = path.name.lower()
    if "field description" in name:
        return "字段说明"
    if path.stat().st_size <= 2:
        return "空/占位文件"
    if path.suffix.lower() == ".xls":
        return xls_group(path.name)
    if path.parent.name.startswith("SportsHealth"):
        return xls_group(path.name)
    return "数据文件"


def build_file_rows() -> list[dict]:
    rows = []
    for path in sorted(ROOT.rglob("*")):
        if not path.is_file():
            continue
        rows.append(
            {
                "path": str(path.relative_to(ROOT)),
                "folder": path.parent.name,
                "category_key": category_key(path),
                "category_name": category_name(path),
                "subcategory": subcategory(path),
                "file_type": path.suffix.lower().lstrip("."),
                "size_bytes": path.stat().st_size,
                "record_count": record_count(path),
                "description": category_desc(path),
            }
        )
    return rows


def build_health_type_counts() -> Counter:
    counts = Counter()
    for path in (ROOT / "Health detail data & description").glob("*.json"):
        try:
            data = tolerant_json(path)
        except Exception:
            continue
        if isinstance(data, list):
            counts.update(rec.get("type") for rec in data if isinstance(rec, dict))
    return counts


def build_sample_type_counts() -> Counter:
    counts = Counter()
    for path in (ROOT / "Sample sequence data & description").glob("*.json"):
        try:
            data = tolerant_json(path)
        except Exception:
            continue
        if isinstance(data, list):
            counts.update(rec.get("type") for rec in data if isinstance(rec, dict))
    return counts


def build_sport_type_counts() -> Counter:
    counts = Counter()
    path = ROOT / "Sport per minute merged data & description" / "sport per minute merged data.json"
    try:
        data = tolerant_json(path)
    except Exception:
        return counts
    for day in data:
        for row in day.get("sportDataUserData") or []:
            counts[row.get("sportType")] += 1
    return counts


def write_csv(path: Path, fieldnames: list[str], rows: list[dict]) -> None:
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def write_markdown(rows: list[dict], health_types: Counter, sample_types: Counter, sport_types: Counter, xls_groups: Counter) -> None:
    total_files = len(rows)
    total_size = sum(r["size_bytes"] for r in rows)
    nonempty = sum(1 for r in rows if r["size_bytes"] > 2)
    records = sum(r["record_count"] or 0 for r in rows)
    lines = [
        "# 华为健康数据分类清单",
        "",
        f"数据源：`{ROOT}`",
        "",
        f"生成时间：{dt.datetime.now(tz=TZ).isoformat()}",
        "",
        f"文件总数：{total_files}",
        f"非空文件数：{nonempty}",
        f"总大小：{total_size:,} bytes",
        f"已解析 JSON 记录数：{records:,}",
        "",
        "## 分类汇总",
        "",
        "| 类别 | 文件数 | 大小(bytes) | 非空文件 | JSON记录数 | 说明 |",
        "|---|---:|---:|---:|---:|---|",
    ]
    by_cat = defaultdict(list)
    for row in rows:
        by_cat[row["category_key"]].append(row)
    for key, cat_rows in sorted(by_cat.items()):
        name = cat_rows[0]["category_name"]
        desc = cat_rows[0]["description"]
        size = sum(r["size_bytes"] for r in cat_rows)
        non = sum(1 for r in cat_rows if r["size_bytes"] > 2)
        rec = sum(r["record_count"] or 0 for r in cat_rows)
        lines.append(f"| {name} | {len(cat_rows)} | {size:,} | {non} | {rec:,} | {desc} |")
    lines += ["", "## 健康明细类型", "", "| 类型ID | 中文名 | 记录数 |", "|---|---:|---:|"]
    for type_id, count in health_types.most_common():
        lines.append(f"| {type_id} | {HEALTH_TYPE_NAMES.get(type_id, '未知')} | {count} |")
    lines += ["", "## 采样序列类型", "", "| 类型ID | 记录数 |", "|---|---:|"]
    for type_id, count in sample_types.most_common():
        lines.append(f"| {type_id} | {count} |")
    lines += ["", "## 运动类型", "", "| 类型ID | 记录数 |", "|---|---:|"]
    for type_id, count in sport_types.most_common():
        lines.append(f"| {type_id} | {count} |")
    lines += ["", "## XLS 业务表分组", "", "| 分组 | 文件数 |", "|---|---:|"]
    for group, count in xls_groups.most_common():
        lines.append(f"| {group} | {count} |")
    lines += ["", "## 注意", "", "- 所有数据仅作整理和风险提示，不构成医疗诊断。", "- 字段说明文件为加密/说明性文件，未做字段展开。"]
    (OUT / "00_README.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    rows = build_file_rows()
    health_types = build_health_type_counts()
    sample_types = build_sample_type_counts()
    sport_types = build_sport_type_counts()
    xls_groups = Counter(r["subcategory"] for r in rows if r["category_key"] == "sportshealth_xls")

    write_csv(
        OUT / "01_file_inventory.csv",
        ["path", "folder", "category_key", "category_name", "subcategory", "file_type", "size_bytes", "record_count", "description"],
        rows,
    )

    by_cat = defaultdict(list)
    for row in rows:
        by_cat[row["category_key"]].append(row)
    cat_rows = []
    for key, items in sorted(by_cat.items()):
        cat_rows.append(
            {
                "category_key": key,
                "category_name": items[0]["category_name"],
                "files": len(items),
                "size_bytes": sum(i["size_bytes"] for i in items),
                "nonempty_files": sum(1 for i in items if i["size_bytes"] > 2),
                "record_count": sum(i["record_count"] or 0 for i in items),
                "description": items[0]["description"],
            }
        )
    write_csv(OUT / "02_category_summary.csv", list(cat_rows[0].keys()) if cat_rows else [], cat_rows)

    summary = {
        "schema_version": "1.0.0",
        "generated_at": dt.datetime.now(tz=TZ).isoformat(),
        "source_root": str(ROOT),
        "total_files": len(rows),
        "total_size_bytes": sum(r["size_bytes"] for r in rows),
        "categories": cat_rows,
        "health_detail_type_counts": [
            {"type": t, "name": HEALTH_TYPE_NAMES.get(t, "未知"), "count": c}
            for t, c in health_types.most_common()
        ],
        "sample_sequence_type_counts": [{"type": t, "count": c} for t, c in sample_types.most_common()],
        "sport_type_counts": [{"type": t, "count": c} for t, c in sport_types.most_common()],
        "xls_groups": [{"group": g, "count": c} for g, c in xls_groups.most_common()],
    }
    (OUT / "03_category_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    write_csv(
        OUT / "04_health_detail_types.csv",
        ["type", "name", "count"],
        [{"type": t, "name": HEALTH_TYPE_NAMES.get(t, "未知"), "count": c} for t, c in health_types.most_common()],
    )
    write_csv(
        OUT / "05_sample_sequence_types.csv",
        ["type", "count"],
        [{"type": t, "count": c} for t, c in sample_types.most_common()],
    )
    write_csv(
        OUT / "06_sport_types.csv",
        ["type", "count"],
        [{"type": t, "count": c} for t, c in sport_types.most_common()],
    )
    write_csv(
        OUT / "07_xls_groups.csv",
        ["group", "count"],
        [{"group": g, "count": c} for g, c in xls_groups.most_common()],
    )
    write_markdown(rows, health_types, sample_types, sport_types, xls_groups)
    print(f"inventory generated: {OUT}")


if __name__ == "__main__":
    main()
