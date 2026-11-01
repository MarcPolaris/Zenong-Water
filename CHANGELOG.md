# 更新日志

版本号与 `manifest.json` 中的 `version` 一致，对应 git tag `v2.1.0`。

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
