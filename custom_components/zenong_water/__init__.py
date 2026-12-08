import logging
import asyncio
import aiohttp
from datetime import timedelta, datetime
import json

from homeassistant.core import HomeAssistant
from homeassistant.config_entries import ConfigEntry
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

# 水厂接口根地址（全站明文 HTTP、无鉴权，account 等同于密码）
API_BASE = "http://adowater.com/ewisdom/dongzhi/"

# 单个请求的超时时间（aiohttp 3.10+ 必须传 ClientTimeout，不能传数字）
REQUEST_TIMEOUT = aiohttp.ClientTimeout(total=30)
SLOW_REQUEST_TIMEOUT = aiohttp.ClientTimeout(total=60)

# 水厂每天 04:57 左右抄表，此后当天数据不会再变。
# 拿到当天抄表后，到次日 05:30 之前不必再全量刷新（给接口一点同步余量）。
DAILY_READ_CUTOFF_HOUR = 5
DAILY_READ_CUTOFF_MINUTE = 30


def _sorted_records(payload):
    """把接口返回的 body 按时间升序排好；无效数据一律返回空列表。"""
    if not isinstance(payload, dict):
        return []
    if payload.get("head", {}).get("result") != "true":
        return []
    body = payload.get("body")
    if not isinstance(body, list):
        return []
    parsed = []
    for item in body:
        if not isinstance(item, dict):
            continue
        try:
            ts = datetime.strptime(str(item.get("time", "")), "%Y-%m-%d %H:%M:%S")
        except (TypeError, ValueError):
            continue
        parsed.append((ts, item))
    parsed.sort(key=lambda x: x[0])
    return [item for _, item in parsed]


def _latest_record(payload):
    """取时间最新的一条记录，没有则返回 None。"""
    records = _sorted_records(payload)
    return records[-1] if records else None


def _to_float(value):
    """把 "1,234.5" 这类字符串转成 float；失败返回 None。"""
    if value is None:
        return None
    try:
        return float(str(value).replace(",", "").replace("，", "").strip())
    except (TypeError, ValueError):
        return None


def _record_date(item):
    """从记录的 time 字段取出 YYYY-MM-DD。"""
    raw = str(item.get("time", "")) if item else ""
    return raw.split(" ")[0] if raw else None


def _usage_date(item):
    """把抄表记录的 time 换算成「用水归属日」。

    水表每天 04:57 左右抄一次，记录里的 time 是**抄表时刻**，不是用水日期。
    一条 0.4 m³ 的记录（time=11-01 04:57）对应的区间是
    「10-31 04:57 → 11-01 04:57」，也就是 10-31 这一天的用水。
    与水厂服务号保持一致：对外展示抄表日期，真正的用水日放属性里，
    所以这个换算只用于 sensor 的属性。

    返回 YYYY-MM-DD；解析失败返回 None。
    """
    day = _record_date(item)
    if not day:
        return None
    try:
        return (datetime.strptime(day, "%Y-%m-%d").date() - timedelta(days=1)).isoformat()
    except (TypeError, ValueError):
        return None


def _previous_month(ym):
    """'2025-01' -> '2024-12'。"""
    year, month = int(ym[:4]), int(ym[5:7])
    return f"{year - 1}-12" if month == 1 else f"{year}-{month - 1:02d}"


def _is_month_end(day):
    """day 是不是所在月的最后一天（用来判断「月末读数」是否已经到位）。"""
    try:
        d = datetime.strptime(day, "%Y-%m-%d").date()
    except (TypeError, ValueError):
        return False
    return (d + timedelta(days=1)).month != d.month


def _monthly_usage_from_readings(records):
    """从抄表记录算出每月用水量 {"YYYY-MM": m³}。

    水表每天 04:57 抄一次，读数是累计值。用「本月最后一天的读数 − 上月
    最后一天的读数」，这个口径与账单完全一致（2024-08 起 23 期账单逐月
    核对，水量误差全部为 0）。

    两个保护：
    - 上月没有月末读数时不算，避免跨月缺口被当成一次性大用量；
    - 本月末尾那条读数必须是当月最后一天的，否则说明这个月还没抄完
      （比如 11 月 1 号刚抄完，不能算成 11 月的用量）。
    """
    last_of_month = {}
    for item in records:
        raw = str(item.get("time", ""))
        if len(raw) < 10:
            continue
        day = raw[:10]
        month = day[:7]
        value = _to_float(item.get("value"))
        if value is None:
            continue
        # 同一天多条时保留时间最晚的那条
        if month not in last_of_month or raw >= last_of_month[month][0]:
            last_of_month[month] = (raw, value)

    usage = {}
    for month in sorted(last_of_month):
        raw, value = last_of_month[month]
        if not _is_month_end(raw[:10]):
            continue
        prev = _previous_month(month)
        if prev in last_of_month:
            delta = round(value - last_of_month[prev][1], 2)
            # 读数倒退说明换表或异常，这种月份不采用
            if delta >= 0:
                usage[month] = delta
    return usage


def _parse_bills(body):
    """把账单接口的一页解析成 {"YYYY-MM": 金额}。

    settleperiod=202510 表示 2025 年 10 月的用水账单（实测与抄表差值
    完全吻合，单价恒为 2.15 元/m³），不要做月份偏移。
    """
    out = {}
    if not isinstance(body, dict):
        return out
    for record in body.get("records") or []:
        if not isinstance(record, dict):
            continue
        period = str(record.get("settleperiod") or "").strip()
        fee = _to_float(record.get("waterfee"))
        if len(period) == 6 and period.isdigit() and fee is not None:
            out[f"{period[:4]}-{period[4:6]}"] = fee
    return out


def _parse_bill_metas(body):
    """把账单接口的一页解析成 {"YYYY-MM": 元信息}。

    元信息含水费流水号 feeseq（查账单明细用）和缴费状态 feetateName
    （"未缴费"/"已缴费"），这两样是账单接口里以前没用上的字段。
    """
    out = {}
    if not isinstance(body, dict):
        return out
    for record in body.get("records") or []:
        if not isinstance(record, dict):
            continue
        period = str(record.get("settleperiod") or "").strip()
        if not (len(period) == 6 and period.isdigit()):
            continue
        out[f"{period[:4]}-{period[4:6]}"] = {
            "feeseq": str(record.get("feeseq") or "").strip() or None,
            "state": record.get("feestateName") or record.get("stateName") or None,
        }
    return out


# 默认轮询间隔（小时）。可在集成"配置"里改，1~24 小时。
# 数据源每天只在 04:57 抄表时更新一次，配合自适应轮询，6 小时足够。
DEFAULT_UPDATE_INTERVAL_HOURS = 6

async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry):
    """通过配置条目设置集成"""
    account = entry.data["account"]
    autoaccount = entry.data["autoaccount"]

    # 读取用户在"配置"里设置的间隔；读不到就用默认值
    try:
        interval_hours = max(1, int(entry.options.get("update_interval", DEFAULT_UPDATE_INTERVAL_HOURS)))
    except (TypeError, ValueError):
        interval_hours = DEFAULT_UPDATE_INTERVAL_HOURS

    # 创建数据协调器
    coordinator = ZenongWaterDataCoordinator(hass, account, autoaccount, interval_hours)

    # 存储协调器
    hass.data.setdefault(DOMAIN, {})
    hass.data[DOMAIN][entry.entry_id] = coordinator

    # 设置平台
    await hass.config_entries.async_forward_entry_setups(entry, ["sensor"])

    # 首次刷新放后台，只刷一次（之前这里和 async_add_entities(..., True) 会各刷一次）
    entry.async_create_background_task(
        hass, coordinator.async_refresh(), f"{DOMAIN}_first_refresh"
    )

    # 修改选项后自动重载，否则新间隔不会生效
    entry.async_on_unload(entry.add_update_listener(_async_options_updated))

    return True

async def _async_options_updated(hass: HomeAssistant, entry: ConfigEntry):
    """选项变更后重载集成"""
    await hass.config_entries.async_reload(entry.entry_id)

async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry):
    """卸载配置条目"""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, ["sensor"])
    if unload_ok:
        hass.data[DOMAIN].pop(entry.entry_id)

    return unload_ok

class ZenongWaterDataCoordinator(DataUpdateCoordinator):
    """协调数据更新的类"""

    def __init__(self, hass, account, autoaccount, interval_hours=DEFAULT_UPDATE_INTERVAL_HOURS):
        """初始化"""
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(hours=interval_hours),
        )
        self._account = account
        self._autoaccount = autoaccount
        self.data = {}

    def _need_full_refresh(self, prev, balance, now):
        """判断这轮是否需要全量刷新（返回 False 时只复用缓存 + 轻量字段）。

        数据源的更新节奏：
        - 抄表/日用量/月年用量：每天 04:57 抄表后变化一次；
        - 账单/缴费记录：按月或用户缴费时变化；
        - 余额/应缴：缴费后立刻变化（getUserByAccount 每轮都会调）。

        所以拿到「今天凌晨的抄表」后，到明天 05:30 前全量都是浪费；
        只拿到昨天的抄表且还没到今天 05:30，也先等抄表。
        例外：余额发生变化说明刚缴过费，强制全量以同步缴费记录。
        """
        # 余额变化优先判断（可能刚缴费，需要同步缴费记录），不能被
        # 下面的抄表日判断提前 return 跳过
        if balance is not None and prev.get("balance") != balance:
            return True
        prev_read_date = str(prev.get("current_meter_date") or "")
        if prev and prev.get("_full_refresh_done"):
            today = now.strftime("%Y-%m-%d")
            yesterday = (now - timedelta(days=1)).strftime("%Y-%m-%d")
            cutoff = now.replace(
                hour=DAILY_READ_CUTOFF_HOUR,
                minute=DAILY_READ_CUTOFF_MINUTE,
                second=0,
                microsecond=0,
            )
            if prev_read_date == today:
                return False  # 今天的抄表已到手，明天 05:30 前不会再变
            if prev_read_date == yesterday and now < cutoff:
                return False  # 今天还没到抄表同步时间，等下一轮
        return True

    async def _async_update_data(self):
        """从水厂接口获取全部数据。

        数据源与口径（2026-11 实测确定）：
          · 抄表读数 meterReadingRecord 支持任意历史区间，不限于 12 个月。
            每月用量 = 本月末读数 − 上月末读数。
          · 账单 getBillingStatementData 分页，可回溯到 2024-08。
            settleperiod=YYYYMM 直接对应 YYYY 年 MM 月的用水（实测 12 个月
            单价恒为 2.15 元/m³，零误差），**不需要减一个月**。
            records 里还带 feeseq（水费流水号）和 feetateName（缴费状态），
            feeseq 可进一步查 getBillingDetail 拿账单明细（阶梯水价构成）。
          · 缴费记录 getPayListData 分页，records[].balance 是该笔缴费金额
            （不是余额），time 是缴费时刻，typeName 是缴费渠道。
          · waterAnalyzeData / getAllWaterListData 只有聚合值，不再使用。
        """
        headers = {
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36 NetType/WIFI MicroMessenger/7.0.20.1781(0x6700143B) MacWechat/3.8.7(0x13080712) UnifiedPCMacWechat(0xf26406f0) XWEB/14304 Flue",
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Accept-Encoding": "gzip, deflate",
            "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
            "Origin": "http://adowater.com",
            "Referer": "http://adowater.com/palm-life/",
            "Connection": "keep-alive",
            "X-Requested-With": "XMLHttpRequest",
        }

        session = async_get_clientsession(self.hass)
        now = dt_util.now()
        today = now.strftime("%Y-%m-%d")
        # 抄表接口的 endtime 不含当天（实测 end=今天 只返回到昨天），
        # 要传明天才能拿到今天凌晨 04:57 抄的那条；用量接口则包含当天。
        read_end = (now + timedelta(days=1)).strftime("%Y-%m-%d")
        current_year = now.year
        last_year = current_year - 1

        try:
            async with asyncio.timeout(180):
                # ---------- 1. 账户信息（一切数据的基础，每轮必调） ----------
                try:
                    async with session.post(
                        f"{API_BASE}getUserByAccount",
                        headers=headers,
                        data={"account": self._account},
                        timeout=REQUEST_TIMEOUT,
                    ) as response:
                        user_data = json.loads(await response.text())
                except (TimeoutError, aiohttp.ClientError) as err:
                    raise UpdateFailed(f"获取账户信息失败: {err}") from err
                except json.JSONDecodeError as err:
                    raise UpdateFailed(f"账户信息不是有效 JSON: {err}") from err

                body = user_data.get("body")
                if not isinstance(body, dict) or not body:
                    raise UpdateFailed("泽农供水接口未返回账户数据")

                balance = _to_float(body.get("balance"))
                payable_amount = _to_float(body.get("sumwaterfee"))
                electronno = str(body.get("electronno") or "").strip()
                if not electronno:
                    raise UpdateFailed("账户信息里没有水表编号 electronno")

                # 账户基础信息（户名/地址/营业网点），轻量轮询时也会同步更新
                account_info = {
                    "username": str(body.get("username") or "").strip() or None,
                    "address": str(body.get("address") or "").strip() or None,
                    "branch": str(body.get("businame") or "").strip() or None,
                    "electronno": electronno,
                }

                # ---------- 2. 自适应：这轮要不要全量刷新？ ----------
                prev = self.data if isinstance(self.data, dict) else {}
                need_full = self._need_full_refresh(prev, balance, now)

                if not need_full:
                    # 轻量轮询：只更新余额/应缴/账户信息，其余复用缓存。
                    # 这轮真正的请求只有 getUserByAccount 一个。
                    result = dict(prev)
                    result["balance"] = balance
                    result["payable_amount"] = payable_amount
                    result.update(account_info)
                    _LOGGER.debug(
                        "轻量轮询：抄表日 %s 未变化，余额 %s → %s",
                        prev.get("current_meter_date"),
                        prev.get("balance"),
                        balance,
                    )
                    return result

                # ---------- 3. 账单：翻页取全（每月水费 + 最新账单元信息） ----------
                bills = {}
                bill_metas = {}
                page = 1
                while page <= 20:
                    try:
                        async with session.post(
                            f"{API_BASE}getBillingStatementData",
                            headers=headers,
                            data={
                                "autoaccount": self._autoaccount,
                                "size": "12",
                                "current": str(page),
                            },
                            timeout=REQUEST_TIMEOUT,
                        ) as response:
                            payload = json.loads(await response.text())
                    except (TimeoutError, aiohttp.ClientError, json.JSONDecodeError) as err:
                        _LOGGER.warning("获取第 %s 页账单失败，已取得的账单继续使用: %s", page, err)
                        break

                    page_body = payload.get("body")
                    if not isinstance(page_body, dict):
                        break
                    got = _parse_bills(page_body)
                    bill_metas.update(_parse_bill_metas(page_body))
                    # 整页都是已知月份 → 已经到底，别再翻
                    if not got or not (set(got) - set(bills)):
                        break
                    bills.update(got)
                    try:
                        pages = int(page_body.get("pages") or 1)
                    except (TypeError, ValueError):
                        pages = 1
                    if page >= pages:
                        break
                    page += 1

                _LOGGER.debug(
                    "账单共 %s 个月：%s ~ %s",
                    len(bills),
                    min(bills) if bills else "-",
                    max(bills) if bills else "-",
                )

                # 最新一期账单（账期最大的那个）
                latest_bill_period = max(bill_metas) if bill_metas else None
                latest_bill_meta = bill_metas.get(latest_bill_period) if latest_bill_period else None

                # ---------- 4. 抄表读数：覆盖前一年 12 月至今 ----------
                # 起点提前到「前一年 12 月」，这样去年 1 月的用量才有上月读数可减。
                read_start = f"{last_year - 1}-12-01"
                try:
                    async with session.post(
                        f"{API_BASE}meterReadingRecord",
                        headers=headers,
                        data={
                            "electronno": electronno,
                            "starttime": read_start,
                            "endtime": read_end,
                            "type": "1",
                        },
                        timeout=SLOW_REQUEST_TIMEOUT,
                    ) as response:
                        reading_payload = json.loads(await response.text())
                except (TimeoutError, aiohttp.ClientError) as err:
                    raise UpdateFailed(f"获取抄表读数失败: {err}") from err
                except json.JSONDecodeError as err:
                    raise UpdateFailed(f"抄表读数不是有效 JSON: {err}") from err

                records = _sorted_records(reading_payload)
                if not records:
                    raise UpdateFailed("抄表读数接口未返回任何记录")

                current = records[-1]
                current_meter_reading = _to_float(current.get("value"))
                current_meter_date = _record_date(current)
                if current_meter_reading is None:
                    raise UpdateFailed("抄表读数记录里没有有效数值")

                last_meter_reading = None
                last_meter_date = None
                if len(records) >= 2:
                    previous = records[-2]
                    last_meter_reading = _to_float(previous.get("value"))
                    last_meter_date = _record_date(previous)

                usage_by_month = _monthly_usage_from_readings(records)
                _LOGGER.debug(
                    "抄表 %s 条（%s 起），算出 %s 个月的用量",
                    len(records),
                    read_start,
                    len(usage_by_month),
                )

                # ---------- 5. 日用水量（非核心，失败只记日志） ----------
                # 与水厂服务号保持一致：日期显示抄表当天；这条数据实际
                # 是前一天的用水，真正的用水日放在 sensor 属性里。
                daily_usage = None
                daily_usage_date = None
                daily_usage_water_date = None
                daily_usage_read_at = None
                try:
                    async with session.post(
                        f"{API_BASE}meterDosageRecord",
                        headers=headers,
                        data={
                            "electronno": electronno,
                            "starttime": (now - timedelta(days=7)).strftime("%Y-%m-%d"),
                            "endtime": today,
                            "type": "1",
                        },
                        timeout=REQUEST_TIMEOUT,
                    ) as response:
                        latest = _latest_record(json.loads(await response.text()))
                    if latest is not None:
                        daily_usage = _to_float(latest.get("value"))
                        daily_usage_date = _record_date(latest)
                        daily_usage_water_date = _usage_date(latest)
                        raw_time = str(latest.get("time") or "").strip()
                        daily_usage_read_at = raw_time or None
                except (TimeoutError, aiohttp.ClientError) as err:
                    _LOGGER.warning("获取日用水量失败: %s", err)
                except json.JSONDecodeError as err:
                    _LOGGER.warning("日用水量返回不是有效 JSON: %s", err)

                # ---------- 6. 缴费记录（非核心，失败只记日志） ----------
                # getPayListData 的 records[].balance 是「该笔缴费金额」，
                # 不是账户余额；time 是缴费时刻，typeName 是缴费渠道。
                last_pay_amount = None
                last_pay_time = None
                last_pay_channel = None
                last_pay_refund = None
                try:
                    async with session.post(
                        f"{API_BASE}getPayListData",
                        headers=headers,
                        data={
                            "autoaccount": self._autoaccount,
                            "size": "3",
                            "current": "1",
                        },
                        timeout=REQUEST_TIMEOUT,
                    ) as response:
                        pay_payload = json.loads(await response.text())
                    pay_body = pay_payload.get("body")
                    pay_records = pay_body.get("records") if isinstance(pay_body, dict) else None
                    if pay_records and isinstance(pay_records[0], dict):
                        first_pay = pay_records[0]
                        last_pay_amount = _to_float(first_pay.get("balance"))
                        last_pay_time = str(first_pay.get("time") or "").strip() or None
                        last_pay_channel = first_pay.get("typeName") or None
                        last_pay_refund = first_pay.get("refund") or None
                except (TimeoutError, aiohttp.ClientError) as err:
                    _LOGGER.warning("获取缴费记录失败: %s", err)
                except json.JSONDecodeError as err:
                    _LOGGER.warning("缴费记录返回不是有效 JSON: %s", err)

                # ---------- 7. 最新账单明细（非核心，失败只记日志） ----------
                # getBillingDetail 返回阶梯水价构成：基本水费、附加费、
                # 污水费、上期/本期读数等。水价 = 基本水费 ÷ 用水量。
                unit_price = None
                price_plan = None
                bill_detail = None
                latest_bill_state = (latest_bill_meta or {}).get("state")
                feeseq = (latest_bill_meta or {}).get("feeseq")
                if feeseq:
                    try:
                        async with session.post(
                            f"{API_BASE}getBillingDetail",
                            headers=headers,
                            data={"feeseq": feeseq},
                            timeout=REQUEST_TIMEOUT,
                        ) as response:
                            detail_payload = json.loads(await response.text())
                        detail_body = detail_payload.get("body")
                        if isinstance(detail_body, dict):
                            base_fee = _to_float(detail_body.get("basewaterfee"))
                            usage = _to_float(detail_body.get("realwaters"))
                            bill_detail = {
                                "period": detail_body.get("settleperiod"),
                                "base_fee": base_fee,
                                "surcharge": _to_float(detail_body.get("suchargefee")),
                                "sewage": _to_float(detail_body.get("dawaterfee")),
                                "usage": usage,
                                "prev_read": _to_float(detail_body.get("umcode")),
                                "curr_read": _to_float(detail_body.get("cmcode")),
                                "freeze_time": detail_body.get("freezetime"),
                                "state": detail_body.get("feestate"),
                            }
                            price_plan = detail_body.get("priceplantype") or None
                            if base_fee is not None and usage:
                                unit_price = round(base_fee / usage, 3)
                    except (TimeoutError, aiohttp.ClientError) as err:
                        _LOGGER.warning("获取账单明细失败: %s", err)
                    except json.JSONDecodeError as err:
                        _LOGGER.warning("账单明细返回不是有效 JSON: %s", err)

                # ---------- 8. 按自然年归集 ----------
                last_year_usage_months = {}
                last_year_fee_months = {}
                current_year_usage_months = {}
                current_year_fee_months = {}

                for month in range(1, 13):
                    ym = f"{last_year}-{month:02d}"
                    if ym in usage_by_month:
                        last_year_usage_months[ym] = usage_by_month[ym]
                    if ym in bills:
                        last_year_fee_months[ym] = bills[ym]

                    ym = f"{current_year}-{month:02d}"
                    if ym in usage_by_month:
                        current_year_usage_months[ym] = usage_by_month[ym]
                    if ym in bills:
                        current_year_fee_months[ym] = bills[ym]

                last_year_usage = round(sum(last_year_usage_months.values()), 2)
                last_year_fee = round(sum(last_year_fee_months.values()), 2)
                current_year_usage = round(sum(current_year_usage_months.values()), 2)
                current_year_fee = round(sum(current_year_fee_months.values()), 2)

                # 上月：本月 1 号往前一天所在的那个月
                previous_month = (now.replace(day=1) - timedelta(days=1)).strftime("%Y-%m")
                last_month_usage = usage_by_month.get(previous_month)
                last_month_fee = bills.get(previous_month)

                result = {
                    "balance": balance,
                    "payable_amount": payable_amount,
                    # 总用水量 = 水表累计读数的最新值（与「本次抄表读数」同源）
                    "total_usage": current_meter_reading,
                    "last_month_usage": last_month_usage,
                    "last_month_fee": last_month_fee,
                    "current_year_label": current_year,
                    "current_year_usage": current_year_usage,
                    "current_year_fee": current_year_fee,
                    "last_year_label": last_year,
                    "last_year_usage": last_year_usage,
                    "last_year_fee": last_year_fee,
                    "current_year_monthly_usage": current_year_usage_months,
                    "current_year_monthly_fee": current_year_fee_months,
                    "last_year_monthly_usage": last_year_usage_months,
                    "last_year_monthly_fee": last_year_fee_months,
                    "monthly_usage": usage_by_month,
                    "monthly_fees": bills,
                    "daily_usage": daily_usage,
                    "daily_usage_date": daily_usage_date,
                    "daily_usage_water_date": daily_usage_water_date,
                    "daily_usage_read_at": daily_usage_read_at,
                    "current_meter_date": current_meter_date,
                    "current_meter_reading": current_meter_reading,
                    "last_meter_date": last_meter_date,
                    "last_meter_reading": last_meter_reading,
                    # 账户信息（getUserByAccount 未用字段）
                    **account_info,
                    # 缴费记录（getPayListData）
                    "last_pay_amount": last_pay_amount,
                    "last_pay_time": last_pay_time,
                    "last_pay_channel": last_pay_channel,
                    "last_pay_refund": last_pay_refund,
                    # 最新账单状态与明细（getBillingStatementData + getBillingDetail）
                    "latest_bill_period": latest_bill_period,
                    "latest_bill_state": latest_bill_state,
                    "latest_bill_fee": bills.get(latest_bill_period) if latest_bill_period else None,
                    "latest_bill_feeseq": feeseq,
                    "unit_price": unit_price,
                    "price_plan": price_plan,
                    "bill_detail": bill_detail,
                    # 标记本轮是全量刷新（自适应轮询用）
                    "_full_refresh_done": True,
                }

                _LOGGER.debug("本轮数据: %s", result)
                return result

        except asyncio.TimeoutError:
            _LOGGER.error("获取泽农供水数据超时")
            raise UpdateFailed("获取数据超时，请检查网络连接或稍后重试") from None
        except UpdateFailed:
            raise
        except Exception as err:
            _LOGGER.error("从泽农供水获取数据时出错: %s", err)
            raise UpdateFailed(f"从泽农供水获取数据时出错: {err}") from err
