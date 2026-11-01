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

# 单个请求的超时时间（aiohttp 3.10+ 必须传 ClientTimeout，不能传数字）
REQUEST_TIMEOUT = aiohttp.ClientTimeout(total=30)
SLOW_REQUEST_TIMEOUT = aiohttp.ClientTimeout(total=60)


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

# 默认轮询间隔（小时）。可在集成“配置”里改，1~24 小时。
DEFAULT_UPDATE_INTERVAL_HOURS = 4

async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry):
    """通过配置条目设置集成"""
    account = entry.data["account"]
    autoaccount = entry.data["autoaccount"]

    # 读取用户在“配置”里设置的间隔；读不到就用默认值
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

    async def _async_update_data(self):
        """从API获取数据"""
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
        
        try:
            # 为每个请求单独设置超时，并适当延长总超时时间
            async with asyncio.timeout(120):  # 总超时 120 秒
                user_data = {}
                usage_data = {}
                billing_data = {}
                daily_usage_data = {}
                meter_reading_data = {}
                
                # 获取用户基本信息
                try:
                    url1 = "http://adowater.com/ewisdom/dongzhi/getUserByAccount"
                    data1 = {"account": self._account}
                    _LOGGER.debug("请求用户信息URL: %s, 数据: %s", url1, data1)
                    async with session.post(url1, headers=headers, data=data1, timeout=REQUEST_TIMEOUT) as response:
                        response_text = await response.text()
                        _LOGGER.debug("用户信息API响应状态: %s", response.status)
                        _LOGGER.debug("用户信息API响应文本: %s", response_text)
                        
                        # 尝试解析JSON
                        try:
                            user_data = json.loads(response_text)
                            _LOGGER.debug("用户信息API解析成功: %s", user_data)
                        except json.JSONDecodeError:
                            _LOGGER.error("用户信息API响应不是有效的JSON: %s", response_text)
                            user_data = {}
                except (asyncio.TimeoutError, aiohttp.ClientError) as err:
                    _LOGGER.warning("获取用户信息失败: %s", err)
                    user_data = {}
                except Exception as err:
                    _LOGGER.error("解析用户信息时出错: %s", err)
                    user_data = {}
                
                # 获取用水分析数据 - 使用更长的超时时间
                try:
                    url2 = "http://adowater.com/ewisdom/dongzhi/waterAnalyzeData"
                    data2 = {"autoaccount": self._autoaccount}
                    _LOGGER.debug("请求用水分析URL: %s, 数据: %s", url2, data2)
                    async with session.post(url2, headers=headers, data=data2, timeout=SLOW_REQUEST_TIMEOUT) as response:
                        response_text = await response.text()
                        _LOGGER.debug("用水分析API响应状态: %s", response.status)
                        _LOGGER.debug("用水分析API响应文本: %s", response_text)
                        
                        # 尝试解析JSON
                        try:
                            usage_data = json.loads(response_text)
                            _LOGGER.debug("用水分析API解析成功: %s", usage_data)
                        except json.JSONDecodeError:
                            _LOGGER.error("用水分析API响应不是有效的JSON: %s", response_text)
                            usage_data = {}
                except (asyncio.TimeoutError, aiohttp.ClientError) as err:
                    _LOGGER.warning("获取用水分析数据失败: %s", err)
                    usage_data = {}
                except Exception as err:
                    _LOGGER.error("解析用水分析数据时出错: %s", err)
                    usage_data = {}
                
                # 获取账单数据
                try:
                    url3 = "http://adowater.com/ewisdom/dongzhi/getBillingStatementData"
                    data3 = {
                        "autoaccount": self._autoaccount,
                        "size": "12",
                        "current": "1"
                    }
                    _LOGGER.debug("请求账单数据URL: %s, 数据: %s", url3, data3)
                    async with session.post(url3, headers=headers, data=data3, timeout=REQUEST_TIMEOUT) as response:
                        response_text = await response.text()
                        _LOGGER.debug("账单数据API响应状态: %s", response.status)
                        _LOGGER.debug("账单数据API响应文本: %s", response_text)
                        
                        # 尝试解析JSON
                        try:
                            billing_data = json.loads(response_text)
                            _LOGGER.debug("账单数据API解析成功: %s", billing_data)
                        except json.JSONDecodeError:
                            _LOGGER.error("账单数据API响应不是有效的JSON: %s", response_text)
                            billing_data = {"body": {"records": []}}
                except (asyncio.TimeoutError, aiohttp.ClientError) as err:
                    _LOGGER.warning("获取账单数据失败: %s", err)
                    billing_data = {"body": {"records": []}}
                except Exception as err:
                    _LOGGER.error("解析账单数据时出错: %s", err)
                    billing_data = {"body": {"records": []}}
                
                today = dt_util.now().strftime("%Y-%m-%d")

                # 从用户信息里取 electronno，后面的日用量/抄表接口都要用
                electronno = ""
                if isinstance(user_data.get("body"), dict):
                    electronno = user_data["body"].get("electronno") or ""

                # 取不到时一律用 None。
                # 绝对不能拿 0 或 totalwater 之类的别字段顶替 —— 之前正是
                # "失败就返回 0" 让统计在 0 与真实读数之间反复跳变，
                # 把长期统计污染成了单月一万多 m³。
                daily_usage = None
                daily_usage_date = None

                if electronno:
                    # 日用水量：最近 7 天，取时间最新的一条
                    try:
                        url4 = "http://adowater.com/ewisdom/dongzhi/meterDosageRecord"
                        data4 = {
                            "electronno": electronno,
                            "starttime": (dt_util.now() - timedelta(days=7)).strftime("%Y-%m-%d"),
                            "endtime": today,
                            "type": "1",
                        }
                        _LOGGER.debug("请求日用水量: %s 参数: %s", url4, data4)
                        async with session.post(
                            url4, headers=headers, data=data4, timeout=REQUEST_TIMEOUT
                        ) as response:
                            response_text = await response.text()
                            _LOGGER.debug("日用水量响应: %s", response_text)
                            latest = _latest_record(json.loads(response_text))
                            if latest is not None:
                                daily_usage = _to_float(latest.get("value"))
                                daily_usage_date = _record_date(latest)
                                _LOGGER.debug("日用水量: %s @ %s", daily_usage, daily_usage_date)
                    except json.JSONDecodeError as err:
                        _LOGGER.warning("日用水量返回不是有效 JSON: %s", err)
                    except (TimeoutError, aiohttp.ClientError) as err:
                        _LOGGER.warning("获取日用水量失败: %s", err)
                else:
                    _LOGGER.warning("未取到 electronno，跳过日用水量查询")

                # 抄表读数：最近 30 天，取最新两条
                current_meter_date = None
                current_meter_reading = None
                last_meter_date = None
                last_meter_reading = None

                if electronno:
                    try:
                        url6 = "http://adowater.com/ewisdom/dongzhi/meterReadingRecord"
                        data6 = {
                            "electronno": electronno,
                            "starttime": (dt_util.now() - timedelta(days=30)).strftime("%Y-%m-%d"),
                            "endtime": today,
                            "type": "1",
                        }
                        _LOGGER.debug("请求抄表读数: %s 参数: %s", url6, data6)
                        async with session.post(
                            url6, headers=headers, data=data6, timeout=REQUEST_TIMEOUT
                        ) as response:
                            response_text = await response.text()
                            _LOGGER.debug("抄表读数响应: %s", response_text)
                            records = _sorted_records(json.loads(response_text))
                            if records:
                                current = records[-1]
                                current_meter_reading = _to_float(current.get("value"))
                                current_meter_date = _record_date(current)
                                if len(records) >= 2:
                                    previous = records[-2]
                                    last_meter_reading = _to_float(previous.get("value"))
                                    last_meter_date = _record_date(previous)
                                _LOGGER.debug(
                                    "抄表: 本次 %s @ %s / 上次 %s @ %s",
                                    current_meter_reading,
                                    current_meter_date,
                                    last_meter_reading,
                                    last_meter_date,
                                )
                    except json.JSONDecodeError as err:
                        _LOGGER.warning("抄表读数返回不是有效 JSON: %s", err)
                    except (TimeoutError, aiohttp.ClientError) as err:
                        _LOGGER.warning("获取抄表读数失败: %s", err)

                # 处理数据 - 添加更详细的日志
                _LOGGER.debug("开始处理API响应数据")
                
                # 账户信息是后续一切数据的基础：拿不到就直接判定整轮失败，
                # 让实体变「不可用」，而不是显示一个假的 0 元余额。
                body = user_data.get("body")
                if not isinstance(body, dict) or not body:
                    raise UpdateFailed("泽农供水接口未返回账户数据")

                # 提取用户信息
                balance = _to_float(body.get("balance"))
                payable_amount = _to_float(body.get("sumwaterfee"))
                _LOGGER.debug("余额: %s, 应缴金额: %s", balance, payable_amount)

                # 提取月度数据
                monthly_usage = {}
                monthly_fees = {}
                last_month_usage = 0
                last_month_fee = 0
                current_year_usage = 0
                current_year_fee = 0
                last_year_usage = 0
                last_year_fee = 0
                # 记录“去年”到底包含了哪几个月 —— 水厂接口只保留近 12 个月，
                # 这个清单通常只有 1~2 项，用来在实体属性里如实说明。
                last_year_months = []
                
                # 获取当前年份和去年年份
                current_year = dt_util.now().year
                last_year = current_year - 1
                
                _LOGGER.debug("当前年份: %s, 去年年份: %s", current_year, last_year)
                
                # 首先尝试从用水分析API获取数据
                if usage_data and isinstance(usage_data, dict) and usage_data.get("head", {}).get("result") == "true":
                    body = usage_data.get("body", {})
                    months = body.get("month", [])
                    water_consumption = body.get("waterConsumption", [])
                    amount_money = body.get("amountMoney", [])
                    
                    _LOGGER.debug("月份数组: %s", months)
                    _LOGGER.debug("用水量数组: %s", water_consumption)
                    _LOGGER.debug("水费数组: %s", amount_money)
                    
                    # 确保数组长度一致
                    min_length = min(len(months), len(water_consumption), len(amount_money))
                    _LOGGER.debug("最小长度: %s", min_length)
                    
                    # 创建一个映射表，将账单月份映射到实际用水月份
                    # 账单月份比实际用水月份晚一个月
                    actual_usage_map = {}
                    
                    for i in range(min_length):
                        bill_month = months[i]
                        usage_str = water_consumption[i]
                        fee_str = amount_money[i]
                        _LOGGER.debug("处理第 %s 个数据: 账单月: %s, 用水量: %s, 水费: %s", i, bill_month, usage_str, fee_str)
                        
                        # 将账单月份转换为实际用水月份
                        # 账单月份格式: YYYYMM
                        # 实际用水月份比账单月份早一个月
                        try:
                            year = int(bill_month[:4])
                            month = int(bill_month[4:6])
                            
                            # 计算实际用水月份
                            if month == 1:
                                actual_year = year - 1
                                actual_month = 12
                            else:
                                actual_year = year
                                actual_month = month - 1
                                
                            actual_month_str = f"{actual_year}{actual_month:02d}"
                            actual_usage_map[actual_month_str] = {
                                "usage": usage_str,
                                "fee": fee_str
                            }
                            
                            _LOGGER.debug("账单月 %s 对应实际用水月 %s", bill_month, actual_month_str)
                            
                        except (ValueError, TypeError) as e:
                            _LOGGER.error("转换月份时出错: %s, 错误: %s", bill_month, e)
                            continue
                    
                    # 处理实际用水数据
                    for actual_month, data in actual_usage_map.items():
                        usage_str = data["usage"]
                        fee_str = data["fee"]
                        
                        try:
                            # 处理可能包含逗号的用水量字符串
                            usage_str_clean = usage_str.replace(",", "").replace("，", "")
                            usage_value = float(usage_str_clean)
                            monthly_usage[actual_month] = usage_value
                            
                            # 计算年度用水量
                            year = int(actual_month[:4])  # 提取年份
                            if year == current_year:
                                current_year_usage += usage_value
                                _LOGGER.debug("实际用水月 %s 的用水量 %s 添加到本年度用水量，当前总计: %s", actual_month, usage_value, current_year_usage)
                            elif year == last_year:
                                last_year_usage += usage_value
                                if actual_month not in last_year_months:
                                    last_year_months.append(actual_month)
                                _LOGGER.debug("实际用水月 %s 的用水量 %s 添加到去年用水量，当前总计: %s", actual_month, usage_value, last_year_usage)
                            else:
                                _LOGGER.debug("实际用水月 %s 的年份 %s 不是当前年份或去年，跳过", actual_month, year)
                                
                        except (ValueError, TypeError) as e:
                            _LOGGER.error("解析用水量时出错: %s, 错误: %s", usage_str, e)
                            monthly_usage[actual_month] = 0
                        
                        try:
                            # 处理可能包含逗号的金额字符串
                            fee_str_clean = fee_str.replace(",", "").replace("，", "")
                            fee_value = float(fee_str_clean)
                            monthly_fees[actual_month] = fee_value
                            
                            # 计算年度水费
                            year = int(actual_month[:4])  # 提取年份
                            if year == current_year:
                                current_year_fee += fee_value
                                _LOGGER.debug("实际用水月 %s 的水费 %s 添加到本年度水费，当前总计: %s", actual_month, fee_value, current_year_fee)
                            elif year == last_year:
                                last_year_fee += fee_value
                                _LOGGER.debug("实际用水月 %s 的水费 %s 添加到去年水费，当前总计: %s", actual_month, fee_value, last_year_fee)
                            else:
                                _LOGGER.debug("实际用水月 %s 的年份 %s 不是当前年份或去年，跳过", actual_month, year)
                                
                        except (ValueError, TypeError) as e:
                            _LOGGER.error("解析金额时出错: %s, 错误: %s", fee_str, e)
                            monthly_fees[actual_month] = 0
                    
                    # 获取最近一个月的实际用水数据
                    if monthly_usage:
                        # 对月份进行排序，获取最近一个月
                        sorted_months = sorted(monthly_usage.keys())
                        last_actual_month = sorted_months[-1] if sorted_months else ""
                        last_month_usage = monthly_usage.get(last_actual_month, 0)
                        last_month_fee = monthly_fees.get(last_actual_month, 0)
                        
                        _LOGGER.debug("最近实际用水月: %s, 用水量: %s, 水费: %s", 
                                     last_actual_month, last_month_usage, last_month_fee)
                
                # 如果用水分析API没有提供数据，尝试从账单数据中提取
                elif billing_data and isinstance(billing_data, dict) and billing_data.get("head", {}).get("result") == "true":
                    records = billing_data.get("body", {}).get("records", [])
                    for record in records:
                        bill_month = record.get("settleperiod", "")
                        if bill_month:
                            try:
                                # 将账单月份转换为实际用水月份
                                year = int(bill_month[:4])
                                month = int(bill_month[4:6])
                                
                                # 计算实际用水月份
                                if month == 1:
                                    actual_year = year - 1
                                    actual_month = 12
                                else:
                                    actual_year = year
                                    actual_month = month - 1
                                    
                                actual_month_str = f"{actual_year}{actual_month:02d}"
                                
                                # 处理可能包含逗号的水费字符串
                                fee_str = str(record.get("waterfee", "0")).replace(",", "").replace("，", "")
                                monthly_fees[actual_month_str] = float(fee_str)
                                
                                # 计算年度水费
                                if actual_year == current_year:
                                    current_year_fee += float(fee_str)
                                elif actual_year == last_year:
                                    last_year_fee += float(fee_str)
                                    if actual_month_str not in last_year_months:
                                        last_year_months.append(actual_month_str)
                                    
                            except (ValueError, TypeError):
                                _LOGGER.error("解析水费时出错: %s", record.get("waterfee"))
                                monthly_fees[actual_month_str] = 0
                    
                    # 对月份进行排序
                    sorted_months = sorted(monthly_fees.keys())
                    if sorted_months:
                        # 获取最近一个月的数据（上个月）
                        last_month = sorted_months[-1] if sorted_months else ""
                        last_month_fee = monthly_fees.get(last_month, 0)
                
                _LOGGER.debug("本年度用水量: %s, 本年度水费: %s", 
                             current_year_usage, current_year_fee)
                _LOGGER.debug("去年用水量: %s, 去年水费: %s", 
                             last_year_usage, last_year_fee)
                
                result = {
                    "balance": balance,
                    # 总用水量 = 水表累计读数的最新值（与「本次抄表读数」同源）
                    "total_usage": current_meter_reading,
                    "payable_amount": payable_amount,  # 使用从API获取的sumwaterfee值
                    "last_month_usage": last_month_usage,
                    "last_month_fee": last_month_fee,
                    "current_year_usage": current_year_usage,
                    "current_year_fee": current_year_fee,
                    "last_year_usage": last_year_usage,
                    "last_year_fee": last_year_fee,
                    "last_year_months": sorted(last_year_months),
                    "daily_usage": daily_usage,
                    "daily_usage_date": daily_usage_date,  # 新增：日用水量日期
                    "monthly_fees": monthly_fees,
                    "monthly_usage": monthly_usage,
                    # 新增抄表数据
                    "current_meter_date": current_meter_date,
                    "current_meter_reading": current_meter_reading,
                    "last_meter_date": last_meter_date,
                    "last_meter_reading": last_meter_reading,
                }
                
                _LOGGER.debug("最终处理结果: %s", result)
                return result
                
        except asyncio.TimeoutError:
            _LOGGER.error("获取泽农供水数据超时")
            raise UpdateFailed("获取数据超时，请检查网络连接或稍后重试")
        except Exception as err:
            _LOGGER.error("从泽农供水获取数据时出错: %s", err)
            raise UpdateFailed(f"从泽农供水获取数据时出错: {err}")
