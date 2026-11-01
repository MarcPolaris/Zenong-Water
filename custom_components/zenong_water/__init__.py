import logging
import asyncio
import aiohttp
import async_timeout
from datetime import timedelta, datetime
import voluptuous as vol
import json
from urllib.parse import urlencode
import re

from homeassistant.core import HomeAssistant
from homeassistant.config_entries import ConfigEntry
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry):
    """通过配置条目设置集成"""
    account = entry.data["account"]
    autoaccount = entry.data["autoaccount"]
    
    # 创建数据协调器
    coordinator = ZenongWaterDataCoordinator(hass, account, autoaccount)
    
    # 存储协调器
    hass.data.setdefault(DOMAIN, {})
    hass.data[DOMAIN][entry.entry_id] = coordinator
    
    # 设置平台
    await hass.config_entries.async_forward_entry_setups(entry, ["sensor"])
    
    # 延迟刷新数据，避免阻塞启动过程
    async def delayed_refresh():
        await asyncio.sleep(10)  # 延迟10秒后刷新
        await coordinator.async_refresh()
    
    hass.async_create_task(delayed_refresh())
    
    return True

async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry):
    """卸载配置条目"""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, ["sensor"])
    if unload_ok:
        hass.data[DOMAIN].pop(entry.entry_id)
    
    return unload_ok

class ZenongWaterDataCoordinator(DataUpdateCoordinator):
    """协调数据更新的类"""

    def __init__(self, hass, account, autoaccount):
        """初始化"""
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(hours=24),  # 24小时更新一次
        )
        self._account = account
        self._autoaccount = autoaccount
        self.data = {}
        # 添加日用水量更新时间的跟踪
        self._last_daily_update = None
        # 添加总用水量更新时间的跟踪
        self._last_total_update = None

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
            async with async_timeout.timeout(120):  # 总超时延长至120秒
                user_data = {}
                usage_data = {}
                billing_data = {}
                daily_usage_data = {}
                total_usage_data = {}
                meter_reading_data = {}  # 新增：抄表数据
                
                # 获取用户基本信息
                try:
                    url1 = "http://adowater.com/ewisdom/dongzhi/getUserByAccount"
                    data1 = {"account": self._account}
                    _LOGGER.debug("请求用户信息URL: %s, 数据: %s", url1, data1)
                    async with session.post(url1, headers=headers, data=data1, timeout=30) as response:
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
                    async with session.post(url2, headers=headers, data=data2, timeout=60) as response:  # 超时时间延长至60秒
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
                    async with session.post(url3, headers=headers, data=data3, timeout=30) as response:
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
                
                # 获取日用水量数据 - 只在上午6点后更新
                current_time = datetime.now()
                should_update_daily = (
                    self._last_daily_update is None or
                    self._last_daily_update.date() < current_time.date() or
                    (current_time.hour >= 6 and self._last_daily_update.date() == current_time.date() and 
                     self._last_daily_update.hour < 6)
                )
                
                daily_usage = 0
                daily_usage_date = None  # 新增：日用水量日期
                total_usage = 0  # 初始化总用水量
                if should_update_daily:
                    try:
                        # 从用户信息中提取electronno
                        electronno = ""
                        if user_data and isinstance(user_data, dict) and user_data.get("head", {}).get("result") == "true":
                            body = user_data.get("body", {})
                            electronno = body.get("electronno", "")
                        
                        if electronno:
                            # 获取日用水量 - 添加时间参数（最近7天）
                            end_date = datetime.now().strftime("%Y-%m-%d")
                            start_date = (datetime.now() - timedelta(days=7)).strftime("%Y-%m-%d")
                            
                            url4 = "http://adowater.com/ewisdom/dongzhi/meterDosageRecord"
                            data4 = {
                                "electronno": electronno,
                                "starttime": start_date,
                                "endtime": end_date,
                                "type": "1"
                            }
                            _LOGGER.debug("请求日用水量URL: %s, 数据: %s", url4, data4)
                            async with session.post(url4, headers=headers, data=data4, timeout=30) as response:
                                response_text = await response.text()
                                _LOGGER.debug("日用水量API响应状态: %s", response.status)
                                _LOGGER.debug("日用水量API响应文本: %s", response_text)
                                
                                # 尝试解析JSON
                                try:
                                    daily_usage_data = json.loads(response_text)
                                    _LOGGER.debug("日用水量API解析成功: %s", daily_usage_data)
                                    
                                    if (daily_usage_data and isinstance(daily_usage_data, dict) and 
                                        daily_usage_data.get("head", {}).get("result") == "true"):
                                        body = daily_usage_data.get("body", [])
                                        if body:
                                            # 按时间排序，获取最新的记录
                                            sorted_body = sorted(body, key=lambda x: x.get('time', ''))
                                            latest_record = sorted_body[-1] if sorted_body else {}
                                            daily_usage = float(latest_record.get('value', 0))
                                            
                                            # 新增：提取日用水量日期
                                            daily_usage_time = latest_record.get('time', '')
                                            if daily_usage_time:
                                                try:
                                                    # 解析完整时间戳，然后格式化为仅日期
                                                    dt = datetime.strptime(daily_usage_time, "%Y-%m-%d %H:%M:%S")
                                                    daily_usage_date = dt.strftime("%Y-%m-%d")
                                                    _LOGGER.debug("日用水量日期: %s, 用水量: %s", daily_usage_date, daily_usage)
                                                except ValueError:
                                                    _LOGGER.error("解析日用水量日期时出错: %s", daily_usage_time)
                                                    daily_usage_date = daily_usage_time.split(' ')[0]  # 简单分割获取日期部分
                                            else:
                                                _LOGGER.debug("未找到日用水量日期")
                                except json.JSONDecodeError:
                                    _LOGGER.error("日用水量API响应不是有效的JSON: %s", response_text)
                                    daily_usage_data = {}
                            
                            # 获取总用水量 - 使用新的API接口
                            # 设置时间范围为最近一个月，确保能获取到足够的数据
                            end_date_total = datetime.now().strftime("%Y-%m-%d")
                            start_date_total = (datetime.now() - timedelta(days=30)).strftime("%Y-%m-%d")
                            
                            url5 = "http://adowater.com/ewisdom/dongzhi/meterReadingRecord"
                            data5 = {
                                "electronno": electronno,
                                "starttime": start_date_total,
                                "endtime": end_date_total,
                                "type": "1"
                            }
                            _LOGGER.debug("请求总用水量URL: %s, 数据: %s", url5, data5)
                            async with session.post(url5, headers=headers, data=data5, timeout=30) as response:
                                response_text = await response.text()
                                _LOGGER.debug("总用水量API响应状态: %s", response.status)
                                _LOGGER.debug("总用水量API响应文本: %s", response_text)
                                
                                # 尝试解析JSON
                                try:
                                    total_usage_data = json.loads(response_text)
                                    _LOGGER.debug("总用水量API解析成功: %s", total_usage_data)
                                    
                                    if (total_usage_data and isinstance(total_usage_data, dict) and 
                                        total_usage_data.get("head", {}).get("result") == "true"):
                                        body = total_usage_data.get("body", [])
                                        if body:
                                            # 按时间排序，获取最新的记录
                                            sorted_body = sorted(body, key=lambda x: x.get('time', ''))
                                            latest_record = sorted_body[-1] if sorted_body else {}
                                            total_usage = float(latest_record.get('value', 0))
                                            _LOGGER.debug("最新总用水量记录: %s, 用水量: %s", latest_record.get('time'), total_usage)
                                except json.JSONDecodeError:
                                    _LOGGER.error("总用水量API响应不是有效的JSON: %s", response_text)
                                    total_usage_data = {}
                            
                            # 更新最后更新时间
                            self._last_daily_update = current_time
                        else:
                            _LOGGER.warning("无法获取electronno，跳过日用水量和总用水量更新")
                    except (asyncio.TimeoutError, aiohttp.ClientError) as err:
                        _LOGGER.warning("获取日用水量或总用水量数据失败: %s", err)
                    except Exception as err:
                        _LOGGER.error("解析日用水量或总用水量数据时出错: %s", err)
                else:
                    _LOGGER.debug("未到日用水量和总用水量更新时间，使用之前的数据")
                    daily_usage = self.data.get("daily_usage", 0)
                    daily_usage_date = self.data.get("daily_usage_date")  # 使用之前的日用水量日期
                    total_usage = self.data.get("total_usage", 0)  # 使用之前的总用水量数据
                
                # 新增：获取抄表数据（独立于日用水量更新）
                current_meter_date = None
                current_meter_reading = 0
                last_meter_date = None
                last_meter_reading = 0
                
                try:
                    # 从用户信息中提取electronno（如果之前没有获取到）
                    electronno = ""
                    if user_data and isinstance(user_data, dict) and user_data.get("head", {}).get("result") == "true":
                        body = user_data.get("body", {})
                        electronno = body.get("electronno", "")
                    
                    if electronno:
                        # 设置时间范围为最近一个月，确保能获取到足够的数据
                        end_date_meter = datetime.now().strftime("%Y-%m-%d")
                        start_date_meter = (datetime.now() - timedelta(days=30)).strftime("%Y-%m-%d")
                        
                        url6 = "http://adowater.com/ewisdom/dongzhi/meterReadingRecord"
                        data6 = {
                            "electronno": electronno,
                            "starttime": start_date_meter,
                            "endtime": end_date_meter,
                            "type": "1"
                        }
                        _LOGGER.debug("请求抄表数据URL: %s, 数据: %s", url6, data6)
                        async with session.post(url6, headers=headers, data=data6, timeout=30) as response:
                            response_text = await response.text()
                            _LOGGER.debug("抄表数据API响应状态: %s", response.status)
                            _LOGGER.debug("抄表数据API响应文本: %s", response_text)
                            
                            # 尝试解析JSON
                            try:
                                meter_reading_data = json.loads(response_text)
                                _LOGGER.debug("抄表数据API解析成功: %s", meter_reading_data)
                                
                                if (meter_reading_data and isinstance(meter_reading_data, dict) and 
                                    meter_reading_data.get("head", {}).get("result") == "true"):
                                    body = meter_reading_data.get("body", [])
                                    if body:
                                        # 按时间排序，获取最新的记录
                                        sorted_body = sorted(body, key=lambda x: x.get('time', ''))
                                        
                                        # 本次抄表数据（最新的一条）
                                        current_record = sorted_body[-1] if sorted_body else {}
                                        current_meter_reading = float(current_record.get('value', 0))
                                        current_meter_time = current_record.get('time', '')
                                        
                                        # 将完整时间戳转换为仅日期格式
                                        if current_meter_time:
                                            try:
                                                # 解析完整时间戳，然后格式化为仅日期
                                                dt = datetime.strptime(current_meter_time, "%Y-%m-%d %H:%M:%S")
                                                current_meter_date = dt.strftime("%Y-%m-%d")
                                                _LOGGER.debug("本次抄表日期: %s, 读数: %s", current_meter_date, current_meter_reading)
                                            except ValueError:
                                                _LOGGER.error("解析本次抄表日期时出错: %s", current_meter_time)
                                                current_meter_date = current_meter_time.split(' ')[0]  # 简单分割获取日期部分
                                        
                                        # 上次抄表数据（倒数第二条）
                                        if len(sorted_body) >= 2:
                                            last_record = sorted_body[-2] if len(sorted_body) >= 2 else {}
                                            last_meter_reading = float(last_record.get('value', 0))
                                            last_meter_time = last_record.get('time', '')
                                            
                                            if last_meter_time:
                                                try:
                                                    # 解析完整时间戳，然后格式化为仅日期
                                                    dt = datetime.strptime(last_meter_time, "%Y-%m-%d %H:%M:%S")
                                                    last_meter_date = dt.strftime("%Y-%m-%d")
                                                    _LOGGER.debug("上次抄表日期: %s, 读数: %s", last_meter_date, last_meter_reading)
                                                except ValueError:
                                                    _LOGGER.error("解析上次抄表日期时出错: %s", last_meter_time)
                                                    last_meter_date = last_meter_time.split(' ')[0]  # 简单分割获取日期部分
                                        else:
                                            _LOGGER.debug("只有一条抄表记录，无法获取上次抄表数据")
                            except json.JSONDecodeError:
                                _LOGGER.error("抄表数据API响应不是有效的JSON: %s", response_text)
                                meter_reading_data = {}
                except (asyncio.TimeoutError, aiohttp.ClientError) as err:
                    _LOGGER.warning("获取抄表数据失败: %s", err)
                    meter_reading_data = {}
                except Exception as err:
                    _LOGGER.error("解析抄表数据时出错: %s", err)
                    meter_reading_data = {}
                
                # 处理数据 - 添加更详细的日志
                _LOGGER.debug("开始处理API响应数据")
                
                # 提取用户信息
                balance = 0
                payable_amount = 0  # 初始化应缴金额
                
                # 如果总用水量没有从新API获取到，则尝试从用户信息API获取（作为备用）
                if total_usage == 0:
                    if user_data and isinstance(user_data, dict) and user_data.get("head", {}).get("result") == "true":
                        body = user_data.get("body", {})
                        try:
                            total_usage = float(body.get("totalwater", 0))
                            _LOGGER.debug("从用户信息API找到总用水量: %s", total_usage)
                        except (ValueError, TypeError):
                            _LOGGER.error("解析总用水量时出错: %s", body.get("totalwater"))
                            total_usage = 0
                
                if user_data and isinstance(user_data, dict) and user_data.get("head", {}).get("result") == "true":
                    body = user_data.get("body", {})
                    try:
                        balance = float(body.get("balance", 0))
                        _LOGGER.debug("找到余额: %s", balance)
                    except (ValueError, TypeError):
                        _LOGGER.error("解析余额时出错: %s", body.get("balance"))
                    
                    # 强制使用API中的sumwaterfee值作为应缴金额
                    try:
                        payable_amount = float(body.get("sumwaterfee", 0))
                        _LOGGER.debug("找到应缴金额: %s", payable_amount)
                    except (ValueError, TypeError):
                        _LOGGER.error("解析应缴金额时出错: %s", body.get("sumwaterfee"))
                        payable_amount = 0
                
                # 提取月度数据
                monthly_usage = {}
                monthly_fees = {}
                last_month_usage = 0
                last_month_fee = 0
                current_year_usage = 0
                current_year_fee = 0
                last_year_usage = 0
                last_year_fee = 0
                
                # 获取当前年份和去年年份
                current_year = datetime.now().year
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
                    "total_usage": total_usage,  # 使用从新API获取的总用水量
                    "payable_amount": payable_amount,  # 使用从API获取的sumwaterfee值
                    "last_month_usage": last_month_usage,
                    "last_month_fee": last_month_fee,
                    "current_year_usage": current_year_usage,
                    "current_year_fee": current_year_fee,
                    "last_year_usage": last_year_usage,
                    "last_year_fee": last_year_fee,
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
