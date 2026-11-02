# 更新日志

版本号与 `manifest.json` 中的 `version` 一致，对应 git tag `v2.2.5`。

## 2.2.5 — 2026-11-02

### 新增
- **集成图标换成官方标识**：`custom_components/zenong_water/brand/` 下补 `icon.png`（256×256）、
  `logo.png`（512×512）、`dark_icon.png`、`dark_logo.png`。此前的 `brand/` 里是两张 1.6 MB
  的 PNG，尺寸和体积都不符合 Home Assistant 的品牌图要求，实际上不会被加载。
- 仓库整理成 HACS 标准结构，补 `README.md`、`CHANGELOG.md`、`hacs.json`、`LICENSE`、`.gitignore`。

### 说明
- 本地 `brand/` 品牌图需要 Home Assistant 2025.3 或更新版本；本项目实测于 2026.10.4。

## 2.2.4 — 2026-11-02

### 修复
- **「日用水量日期」改回抄表日**，与水厂服务号显示保持一致：11-02 04:57 抄到的那条 0.2 m³，
  日期显示 11-02。
- 真正的用水日移到属性 `用水日期`（比抄表日早一天），另保留 `抄表时间`、`统计区间`。
- 撤销 2.2.2「实体值统一减一天」的改法（用户核对服务号后确认以抄表日为准）。

## 2.2.3 — 2026-11-01

### 修复
- **抄表读数一直慢一天**：`meterReadingRecord` 的 `endtime` 不含当天（实测 `end=今天`
  只返回到昨天），而 `meterDosageRecord` 包含当天。改为传 `now + 1 天`，
  「本次抄表读数」由 306.6 @10-31 修正为 307.0 @11-01。
- **月度用量加月末校验**：新增 `_is_month_end()`，某月最后一条读数必须是当月最后一天，
  否则不计入该月。避免 11 月刚开头就被算成 0.4 m³。

## 2.2.2 — 2026-11-01

### 修复
- 日用水量日期改为「抄表日 − 1 天」（`_usage_date()`）：接口返回的 `time` 是抄表时刻，
  一条记录覆盖「前一日 04:57 → 当日 04:57」，归属日应早一天。
- 日用水量实体新增属性：`用水日期`、`抄表时间`、`统计区间`；数据键新增 `daily_usage_read_at`。

> 该改法在 2.2.4 按用户要求回退为「显示抄表日」，属性保留。

## 2.2.1 — 2026-11-01

### 改进
- 「去年用水量 / 去年水费」的属性里增加一行 `逐月`：
  `1月 12.20  2月 11.20 …`，一眼看全 12 个月。原来的 12 条明细全部保留。
  起因：19 条属性在新版「更多信息」弹窗里需要滚动，手机上容易看漏。

## 2.2.0 — 2026-11-01

### 重写数据获取
- 删除 `waterAnalyzeData` 请求：它只有固定 12 个月窗口、首月还是聚合值，是「只能查近一年」的根源。
- 账单改为**翻页拉全**（`size=12`，最多 20 页，整页都是已知月份即停），并删掉「账单月 − 1」的错误偏移。
- 抄表区间扩到「前一年 12-01 → 今天」，一次拿到当前读数、上次读数、各月末读数。
- 新增 `_monthly_usage_from_readings()`：本月用量 = 本月末读数 − 上月末读数。
  该口径与 2024-08 起 23 期账单逐月比对，误差全部为 0。
- 新增 `_parse_bills()`、`_previous_month()`。
- 新数据键：`last_year_monthly_usage` / `last_year_monthly_fee` /
  `current_year_monthly_usage` / `current_year_monthly_fee` / `last_year_label` / `current_year_label`。
- 两个「去年」实体抽成 `_ZenongWaterLastYearBase`：值为全年合计，属性为 12 个月明细。

### 结果
- 去年 121.7 m³ / 261.67 元，12 个月齐全（2.1.0 只算出两条、合计 43.86）。

## 2.1.0 — 2026-11-01

### 修复
- 删除 `totalwater` 兜底：该字段实为「上月用量」，不是累计值，误用会污染长期统计。
- 核心数据缺失时 `raise UpdateFailed`，不再静默返回 0（否则 HA 会记下假的 0）。
- `async_timeout` → `asyncio.timeout`；`timeout=int` → `aiohttp.ClientTimeout`
  （aiohttp 3.10+ 传数字会直接报错）。
- 删除重复的 url5 请求。

### 重构
- 抽出 `_sorted_records()` / `_latest_record()` / `_to_float()` / `_record_date()` 统一解析。
- 轮询间隔改为读 `entry.options`（默认 4 小时，可在集成「配置」里改）。
- `config_flow.py` 去掉 `self.config_entry = ...`（HA 2024+ 里是只读属性）。
- `manifest.json` 去掉 `requirements: aiohttp`（内置），加 `integration_type: hub`。

## 2.0.0 — 2026-11-01

- 初始版本：抓取水厂微信服务号的接口，提供余额、应缴、抄表读数、日/月/年用水量与水费实体。
- 已知问题（后续版本修复）：`totalwater` 被当作累计水量、失败时静默返回 0、
  「去年」只能算出两条、`aiohttp` 超时参数写法已过时。

---

## 版本号约定

- `2.x.0`：结构性改动（数据来源、口径、实体、配置项）。
- `2.x.y`：修复与小改进，语义不变。
