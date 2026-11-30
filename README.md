# 健康智能体

一个可扩展的“快慢脑”健康风险提示系统。快脑在本地做标准化特征计算和风险检测，慢脑接入硅基流动等 LLM API，对风险事件做解释和推送文案生成。

> 本项目只做健康风险提示，不构成医疗诊断。高风险信号必须建议用户尽快就医。

## 架构

```text
健康数据导出 / 动态 CSV
    ↓
ingest/          数据接入、标准化
    ↓
features/        日特征、基线、梯度、质量
    ↓
medical/         医学指标阈值与风险评分
    ↓
fast_brain/      快脑：规则 + 统计异常检测 + 风险事件
    ↓
slow_brain/      慢脑：LLM 分析解释
    ↓
push/            推送
    ↓
backend/         动态后台、定时分析、日志流、CSV 回访
```

## 目录结构

```text
main.py                  统一入口，支持单次分析和后台服务
config/                  配置和 .env 示例
schema/                  数据契约和标准化模型
ingest/                  华为健康接入 + 动态 CSV 接入
features/                特征工程、窗口规范、梯度计算
medical/                 医学指标阈值和分域风险评分
fast_brain/              快脑异常检测和风险引擎
slow_brain/              慢脑 Provider 和提示词
push/                    推送接口
storage/                 输出存储
visualization/           可选图表
backend/                 动态后台服务
tests/                   单元测试与 smoke 数据
legacy/                  早期脚本归档
```

## 数据契约

数据包统一使用 `DataEnvelope` 包装，包含：

- `schema_version`
- `subject_id`
- `timezone`
- `generated_at`
- `data_source`
- `data_quality`
- `payload`

时间统一为 ISO 8601，数值统一保留单位，关键生理信号缺失时不插值。详细字段规范见 `schema/data_contract.json`。

## 特征工程规范

- 原始时间步长：`1m` 或事件级
- 特征时间步长：`1D`
- 基线窗口：`7/14/30` 天
- 趋势窗口：`7` 天
- 梯度方法：线性回归斜率，单位 `/day`
- 有效天数不足时不计算梯度
- 心率日覆盖不足 60 条采样时标记 `heart_rate_low_coverage`
- 血氧日覆盖不足 5 条采样时标记 `spo2_low_coverage`
- 睡眠有效时长不足 4 小时时不作为有效睡眠

所有阈值都可以在 `config/settings.json` 中调整。

## 医学指标与风险评分

`medical/indicators.py` 定义医学阈值：

- 静息心率：85 bpm 偏高，95 bpm 高风险
- 动态心率 P90：120 bpm 偏高，140 bpm 高风险
- 血氧：94% 关注，92% 偏低，90% 低风险，85% 严重
- RDI：5 轻度，15 中度，30 重度
- 打鼾频率、睡眠评分、睡眠效率、深睡占比
- 压力、运动量突增、心率告警聚集

`medical/scoring.py` 输出 0-100 分域评分：

```text
cardiac       心脏负荷
hypoxia       缺氧
sleep_apnea   睡眠呼吸暂停
fatigue       疲劳/自主神经负荷
composite     综合风险
severity      low / medium / high / critical
```

## 动态后台

一键启动（使用自带 smoke CSV）：

```powershell
.\start_backend.ps1
```

或：

```bat
start_backend.bat
```

自定义 CSV：

```powershell
.\start_backend.ps1 -CsvPath "C:\你的数据\health_daily.csv"
```

单次分析：

```powershell
.\start_analysis.ps1
```

或：

```bat
start_analysis.bat
```

后台支持：

- 定时扫描动态 CSV
- 自动重新计算特征、风险和医学评分
- 后台日志动态写入，可随时查看
- 推送消息记录
- 手动触发分析
- SSE 日志流

## 可视化监控台

2026 上半年完整数据已整理为：

```text
output/dynamic_2026_h1.csv
```

共 181 天真实数据。

一键演示（真实 2026 上半年数据 + 每 5 秒追加一天模拟数据，前端约每 10-15 秒弹出新报告）：

```powershell
.\start_demo.ps1
```

打开浏览器访问：

```text
http://127.0.0.1:8000
```

监控台包含：总览、日特征、动态告警、异常报告、推送记录、后台日志。

静态页面位于 `web/`，后端通过 `/` 和 `/app/...` 提供。

启动后台：

```powershell
C:\Users\Lenovo\miniconda3\python.exe main.py --serve --csv-path tests\fixtures\smoke.csv --interval 60
```

默认地址：

```text
http://127.0.0.1:8000
```

接口：

```text
GET  /api/v1/status
GET  /api/v1/daily?limit=30
GET  /api/v1/events
GET  /api/v1/alerts
GET  /api/v1/reports
GET  /api/v1/push
GET  /api/v1/logs?lines=100
GET  /api/v1/logs/stream
POST /api/v1/analyze
```

## 单次分析

## 动态监测规则

后台每 60 秒扫描一次动态数据，特征步长为 1 天，动态监测按 3/7/14/30 天窗口运行：

- 静息心率 3 日均值 ≥90：高风险
- 静息心率 7 日均值 ≥85：关注
- 动态心率 P90 7 日均值 ≥130：高风险
- SpO2 3 日均值 <94：关注
- SpO2 3 日均值 <92：高风险
- 最低血氧 7 日最低 <90：高风险
- 最低血氧 7 日最低 <85：严重
- RDI 7 日均值 ≥15：睡眠呼吸暂停高风险
- RDI 7 日均值 ≥30：严重
- 运动负荷 ACWR >1.5：运动负荷上升
- 运动负荷 ACWR >2.0：过度训练风险
- 多个维度同时高风险：自动升级为 critical

预警程度：`low / medium / high / critical`。达到 medium 及以上会自动进入推送记录，可通过 `/api/v1/alerts` 查询。

同一时间窗内出现多重异常时，会合并为动态异常报告，包含日期、时间窗、异常数量、涉及维度、风险分析和建议，通过 `/api/v1/reports` 查询并进入推送记录。

```powershell
C:\Users\Lenovo\miniconda3\python.exe main.py --slow-brain-mode mock
```

生成图表：

```powershell
C:\Users\Lenovo\miniconda3\python.exe main.py --slow-brain-mode mock --chart
```

## 硅基流动接入

复制 `config/.env.example` 为 `.env` 后填写：

```env
SILICONFLOW_API_KEY=你的key
SILICONFLOW_BASE_URL=https://api.siliconflow.cn/v1
SILICONFLOW_MODEL=deepseek-ai/DeepSeek-V3.2
```

运行：

```powershell
C:\Users\Lenovo\miniconda3\python.exe main.py --slow-brain-mode siliconflow
```

密钥文件已被 `.gitignore` 忽略。测试完成后请删除 `.env`。

## 输出

单次分析输出到 `output/`：

- `normalized_health_data.json`：标准化日特征包
- `risk_events.json`：快脑风险事件
- `slow_brain_result.json`：慢脑解释
- `health_analysis.png`：可选图表

## 扩展点

- 新数据源：实现 `ingest/base.py` 的 `HealthDataSource`
- 新异常检测：实现 `fast_brain/base.py` 的 `AnomalyDetector`
- 新慢脑模型：实现 `slow_brain/base.py` 的 `SlowBrainProvider`
- 新推送渠道：实现 `push/base.py` 的 `Notifier`
- 新存储：实现 `storage/base.py` 的 `HealthStore`
- 新后台数据源：实现 CSV/数据库/API 数据源并注册到 `backend/scheduler.py`

## 测试

```powershell
C:\Users\Lenovo\miniconda3\python.exe -m unittest discover -s tests -v
```

## 数据分类清单

已生成华为健康数据完整分类文件，位于 `inventory/`：

- `00_README.md`：可读目录
- `01_file_inventory.csv`：全部 183 个文件明细
- `02_category_summary.csv`：分类汇总
- `03_category_summary.json`：机器可读汇总
- `04_health_detail_types.csv`：健康明细类型计数
- `05_sample_sequence_types.csv`：采样序列类型计数
- `06_sport_types.csv`：运动类型计数
- `07_xls_groups.csv`：XLS 业务表分组

重新生成：

```powershell
C:\Users\Lenovo\miniconda3\python.exe tools\build_data_inventory.py
```
