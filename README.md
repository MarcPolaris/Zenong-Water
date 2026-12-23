<div align="center">

# 泽农供水

**泽农供水微信服务号 · Home Assistant 集成**<br>
**A Home Assistant integration for the Zenong Water utility**

*余额 · 抄表读数 · 日 / 月 / 年用水量与水费 · 能源面板*

[![Home Assistant Marketplace](https://img.shields.io/badge/Home%20Assistant-Marketplace-41BDF5.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=MarcPolaris&repository=Zenong-Water&category=integration)
[![Home Assistant](https://img.shields.io/badge/Home%20Assistant-2024.11%2B-41BDF5.svg)](https://www.home-assistant.io/)
[![Version](https://img.shields.io/github/v/release/MarcPolaris/Zenong-Water)](https://github.com/MarcPolaris/Zenong-Water/releases)
[![License](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

[![Open in Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=MarcPolaris&repository=Zenong-Water&category=integration)

**简体中文** | [English](README.en.md)
</div>

---

把水厂微信服务号的用水数据接进 Home Assistant：账户余额、应缴金额、抄表读数、日 / 月 / 年用水量与水费，并可直接用于能源面板的水表卡片。

> 非官方集成，与水厂无关。数据来自服务号网页背后的接口，随时可能变化。

## 功能

- **20 个传感器实体**：余额、应缴、本次 / 上次抄表读数与日期、日用水量、上次缴费（金额与时间）、账单缴费状态、当前水价、账户信息、上月、年度、去年
- **「去年」「年度」两个实体**：值是全年合计，属性里是 12 个月的逐月明细，另有一行 `逐月` 速览
- **口径与水厂账单一致**：月度用量按月末读数差计算，2024-08 起 23 期账单逐月核对，误差全部为 0
- **支持长期统计**：日用水量带 `last_reset`，可在能源面板里按日 / 月 / 年查看
- 轮询间隔可配（1~24 小时，默认 6 小时）
- 实体名随界面语言切换：中文界面用中文名，英文界面用英文名（实体 ID 不变）

## 实体一览

| 实体 | 单位 | 说明 |
|:--|:--|:--|
| 账户余额 | 元 | 预存余额 |
| 应缴金额 | 元 | 当前待缴水费 |
| 总用水量 | m³ | 水表累计读数对应的累计用水量（`total_increasing`，适合能源面板） |
| 本次抄表读数 | m³ | 最近一次抄表的水表读数（累计值） |
| 本次抄表日期 | — | 上面那条读数的抄表日期 |
| 上次抄表读数 | m³ | 上一次抄表的读数 |
| 上次抄表日期 | — | 上面那条读数的抄表日期 |
| 日用水量 | m³ | 最近一次抄表相对上一次的读数差，带 `last_reset`，可直接用于能源面板 |
| 日用水量日期 | — | 与水厂服务号一致，显示抄表当天 |
| 上月用水量 / 上月水费 | m³ / 元 | 上一个自然月 |
| 年度用水量 / 年度水费 | m³ / 元 | 当年 1 月至今 |
| 去年用水量 / 去年水费 | m³ / 元 | 去年全年合计，属性含 12 个月明细 |
| 上次缴费金额 | 元 | 最近一次缴费，属性含缴费渠道（公众号微信等）与冲红状态 |
| 上次缴费时间 | — | 最近一次缴费的时刻 |
| 账单缴费状态 | — | 最新一期账单是否已缴（未缴费 / 已缴费），属性含账期、金额、水费流水号 |
| 当前水价 | 元/m³ | 最近账单的实际单价（基本水费 ÷ 用水量），属性含计价方式、附加费、污水处理费 |
| 账户信息 | — | 诊断类：户名、地址、营业网点、水表编号 |

## 安装

**Marketplace（推荐）**

[![在 Marketplace 中打开](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=MarcPolaris&repository=Zenong-Water&category=integration)

Home Assistant 2026.11 起，HACS 已被内置的 **Marketplace（应用市场）** 取代。本仓库不在默认目录中，需要按链接添加：

1. **设置 → Marketplace → 右上角「从链接添加」**。
2. 粘贴 `https://github.com/MarcPolaris/Zenong-Water`。内容类型会自动识别为**集成**；如果弹窗要求选择，请手动选「集成」。
3. 打开仓库页面，点 **安装**。
4. 若 Home Assistant 提示需要重启，从「修复」里重启，再到**设置 → 设备与服务**添加集成。

从 HACS 升级过来的用户无需任何操作——升级到 2026.11 或更新版本时，已安装内容和自定义仓库会自动迁移。

<details>
<summary>Home Assistant 2026.10 及更早（HACS）</summary>

1. HACS → 右上角 ⋮ → **自定义存储库** → 添加 `https://github.com/MarcPolaris/Zenong-Water`，类别选**集成**。
2. 搜索 **泽农供水** 并安装。
3. 重启 Home Assistant。

</details>

**手动安装**

1. 把本仓库的 `custom_components/zenong_water` 整个目录复制到 HA 配置目录下的 `custom_components/`
2. 重启 Home Assistant
3. 设置 → 设备与服务 → 添加集成 → 搜索「泽农供水」

> 目录名请保持 `zenong_water`。如果之前手动部署过名为 `Zenong_Water` 的目录，先把旧目录删掉，两个同时存在会因 domain 重复而加载失败。手动安装不会收到更新通知。

#### 更新

Marketplace 会为本仓库创建一个 update 实体，新版本出现在**设置 → 更新**中并附带发布说明；更新集成后需重启 Home Assistant 生效。

#### 卸载

在 Marketplace 打开本仓库页面，右上角三点菜单 → **卸载**。若集成仍在配置中，先在**设置 → 设备与服务**中删除该条目，或直接选「删除并卸载」。

## 配置

| 字段 | 说明 |
|:--|:--|
| `account` | 服务号登录用的户号 |
| `autoaccount` | 账单接口用的内部账号，与户号不同，可从账户信息接口取得 |

添加后可进 **集成 → 泽农供水 → 配置** 修改轮询间隔（1~24 小时）。

## 数据口径（建议先读）

水表每天 **04:57 左右**自动抄一次，接口返回的时间是**抄表时刻**，不是用水日期：

- 「本次抄表读数 / 日期」= 最近一条抄表记录。例：11-02 04:57 抄到 307.2，日期显示 11-02
- 「日用水量」= 这条读数减去上一条（307.2 − 307.0 = 0.2 m³）。这 0.2 m³ 实际是**前一天（11-01）**的用水，所以实体属性里单独给出：

  ```
  日用水量 = 0.2 m³
    用水日期: 2026-11-01      ← 这 0.2 属于哪一天
    抄表时间: 2026-11-02 04:57:48
    统计区间: 前一日 04:57 → 2026-11-02 04:57
  ```

- **月度用量** = 本月最后一天的读数 − 上月最后一天的读数。只有当月最后一天的读数到位后才结算，月初不会把半天的用量当成整月
- **「去年」「年度」实体**：`state` 是全年合计，属性里是 12 条明细（`2025年1月` 这种键名），外加一行 `逐月` 速览

## 已知限制

- 接口是明文 HTTP、零鉴权，`account` 基本等同密码，请勿公开
- 只能读取，不能缴费
- 本地品牌图标（`brand/` 目录）需要 Home Assistant **2026.3** 或更新版本才显示
- 依赖水厂网页接口，若对方改版则可能失效

## 版本

当前版本 **2.4.3**，完整改动见 [CHANGELOG.md](CHANGELOG.md)，每个版本对应一个 git tag。

## 许可

[MIT](LICENSE)
