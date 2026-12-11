<div align="center">

# Zenong Water

**A Home Assistant integration for the Zenong Water utility**<br>
**泽农供水微信服务号 · Home Assistant 集成**

*Balance · Meter readings · Daily / monthly / yearly usage & fees · Energy panel ready*

[![HACS Custom](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://github.com/hacs/integration)
[![Home Assistant](https://img.shields.io/badge/Home%20Assistant-2024.11%2B-41BDF5.svg)](https://www.home-assistant.io/)
[![Version](https://img.shields.io/github/v/release/MarcPolaris/Zenong-Water)](https://github.com/MarcPolaris/Zenong-Water/releases)
[![License](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

[![Open in HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=MarcPolaris&repository=Zenong-Water&category=integration)

English | [简体中文](README.zh-Hans.md)
</div>

---

Bring the water utility's WeChat service-account data into Home Assistant: account balance, amount due, meter readings, daily / monthly / yearly water usage and fees — ready for the water-meter card in the Energy panel.

> Unofficial integration, not affiliated with the water utility. Data comes from the endpoints behind the service-account web pages and may change at any time.

## Features

- **20 sensor entities**: balance, amount due, current / previous meter readings with dates, daily usage, last payment (amount & time), bill payment status, unit price, account info, last month, this year, last year
- **"This year" / "Last year" entities**: the state is the full-year total, the attributes hold all 12 monthly breakdowns, plus a `monthly` quick view
- **Matches the utility's bills**: monthly usage is computed from end-of-month reading differences — verified against 23 bills since 2024-08 with zero discrepancy
- **Long-term statistics**: daily usage carries `last_reset`, so it can be viewed per day / month / year in the Energy panel
- Configurable polling interval (1–24 hours, default 6)

## Entities

| Entity | Unit | Description |
|:--|:--|:--|
| Account balance | CNY | Prepaid balance |
| Amount due | CNY | Current unpaid water fee |
| Total water usage | m³ | Cumulative usage corresponding to the meter's total reading (`total_increasing`, suitable for the Energy panel) |
| Current meter reading | m³ | Latest meter reading (cumulative) |
| Current reading date | — | Date of the reading above |
| Previous meter reading | m³ | The reading before that |
| Previous reading date | — | Date of the reading above |
| Daily water usage | m³ | Difference between the latest reading and the previous one, with `last_reset`, ready for the Energy panel |
| Daily usage date | — | Shown as the reading day, consistent with the utility's service account |
| Last month usage / fee | m³ / CNY | Previous calendar month |
| This year usage / fee | m³ / CNY | January to now this year |
| Last year usage / fee | m³ / CNY | Full total for last year, attributes include all 12 months |
| Last payment amount | CNY | Most recent payment, attributes include channel (WeChat etc.) and refund status |
| Last payment time | — | Timestamp of the most recent payment |
| Bill payment status | — | Whether the latest bill is paid ("Paid" / "Unpaid"), attributes include period, amount and fee sequence no. |
| Unit price | CNY/m³ | Actual price from the latest bill (base fee ÷ usage), attributes include pricing plan, surcharge and sewage fee |
| Account info | — | Diagnostic: holder name, address, branch office, meter number |

## Installation

### Option 1: HACS

1. HACS → top-right menu → **Custom repositories**
2. Add `https://github.com/MarcPolaris/Zenong-Water`, category **Integration**
3. Search for "Zenong Water" in HACS → Download
4. Restart Home Assistant

### Option 2: Manual

1. Copy the `custom_components/zenong_water` directory from this repo into `custom_components/` under your HA config directory
2. Restart Home Assistant
3. Settings → Devices & Services → Add Integration → search "Zenong Water"

> Keep the directory name `zenong_water`. If a directory named `Zenong_Water` was deployed manually before, delete the old one first — having both causes a duplicate-domain load failure.

## Configuration

| Field | Description |
|:--|:--|
| `account` | Customer account number used to log in to the service account |
| `autoaccount` | Internal account used by the billing API — different from the account number, obtained from the account-info API |

After setup, go to **Settings → Devices & Services → Zenong Water → Configure** to change the polling interval (1–24 hours).

## Data semantics (read this first)

The meter is read automatically once a day at around **04:57**, and the API returns the **reading timestamp**, not the usage date:

- "Current reading / date" = the latest meter record. Example: a reading of 307.2 taken at 04:57 on 11-02 shows date 11-02
- "Daily usage" = this reading minus the previous one (307.2 − 307.0 = 0.2 m³). That 0.2 m³ actually belongs to the **previous day (11-01)**, so the entity attributes report it separately:

  ```
  Daily usage = 0.2 m³
    Usage date: 2026-11-01        ← which day the 0.2 belongs to
    Reading time: 2026-11-02 04:57:48
    Interval: prev day 04:57 → 2026-11-02 04:57
  ```

- **Monthly usage** = last day-of-month reading − previous month's last-day reading. It only settles once the last day of the month has a reading, so the first days of a month are never counted as a full month
- **"This year" / "Last year" entities**: `state` is the full-year total; attributes hold 12 entries (keys like `2025年1月`) plus a `monthly` quick view

## Known limitations

- The API is plain HTTP with zero authentication; treat `account` as a password and never share it publicly
- Read-only — paying bills is not supported
- Local brand icons (`brand/`) require Home Assistant **2026.3** or newer to display
- Depends on the utility's web API and may break if it gets redesigned

## Versions

Current version **2.3.0**; see [CHANGELOG.md](CHANGELOG.md) for details, one git tag per release.

## License

[MIT](LICENSE)
