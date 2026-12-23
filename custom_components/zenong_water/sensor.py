import logging
from datetime import datetime
from homeassistant.components.sensor import (
    SensorEntity,
    SensorDeviceClass,
    SensorStateClass,
)
from homeassistant.helpers.entity import Entity, EntityCategory
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.util import dt as dt_util

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

async def async_setup_entry(hass, config_entry, async_add_entities):
    """通过配置条目设置传感器平台"""
    coordinator = hass.data[DOMAIN][config_entry.entry_id]
    
    # 从配置条目中获取账户信息
    account = config_entry.data["account"]
    autoaccount = config_entry.data["autoaccount"]
    
    sensors = [
        ZenongWaterBalanceSensor(coordinator, config_entry, account),
        ZenongWaterTotalUsageSensor(coordinator, config_entry, account),
        ZenongWaterPayableAmountSensor(coordinator, config_entry, account),
        ZenongWaterLastMonthUsageSensor(coordinator, config_entry, account),
        ZenongWaterLastMonthFeeSensor(coordinator, config_entry, account),
        ZenongWaterCurrentYearUsageSensor(coordinator, config_entry, account),
        ZenongWaterCurrentYearFeeSensor(coordinator, config_entry, account),
        ZenongWaterLastYearUsageSensor(coordinator, config_entry, account),
        ZenongWaterLastYearFeeSensor(coordinator, config_entry, account),
        ZenongWaterDailyUsageSensor(coordinator, config_entry, account),  # 添加日用水量传感器
        ZenongWaterDailyUsageDateSensor(coordinator, config_entry, account),  # 新增：日用水量日期传感器
        # 添加抄表相关传感器
        ZenongWaterCurrentMeterReadingSensor(coordinator, config_entry, account),
        ZenongWaterCurrentMeterDateSensor(coordinator, config_entry, account),
        ZenongWaterLastMeterReadingSensor(coordinator, config_entry, account),
        ZenongWaterLastMeterDateSensor(coordinator, config_entry, account),
        # 缴费、账单状态、水价、账户信息
        ZenongWaterLastPayAmountSensor(coordinator, config_entry, account),
        ZenongWaterLastPayTimeSensor(coordinator, config_entry, account),
        ZenongWaterBillStateSensor(coordinator, config_entry, account),
        ZenongWaterUnitPriceSensor(coordinator, config_entry, account),
        ZenongWaterAccountInfoSensor(coordinator, config_entry, account),
    ]
    
    async_add_entities(sensors, True)

class ZenongWaterSensorBase(CoordinatorEntity, SensorEntity):
    """泽农供水传感器基类 - 使用 CoordinatorEntity"""

    def __init__(self, coordinator, config_entry, account):
        """初始化传感器"""
        super().__init__(coordinator)
        self._config_entry = config_entry
        self._account = account

    @property
    def name(self) -> str | None:
        """中文界面用中文名，其它语言用英文名。"""
        en = getattr(self, "_attr_name_en", None)
        if en and self.hass is not None:
            lang = (self.hass.config.language or "zh-Hans").lower()
            if not lang.startswith("zh"):
                return en
        return getattr(self, "_attr_name", None)

    @property
    def device_info(self) -> DeviceInfo:
        """返回设备信息 - 让所有传感器关联到同一个设备"""
        info = {
            "identifiers": {(DOMAIN, self._config_entry.entry_id)},  # 使用配置条目ID作为设备标识符
            "manufacturer": "泽农供水",
            "name": "物联网水表",  # 设备名称
        }
        electronno = (self.coordinator.data or {}).get("electronno")
        if electronno:
            info["serial_number"] = str(electronno)
        return DeviceInfo(**info)

    @property
    def available(self):
        """返回实体是否可用"""
        return self.coordinator.last_update_success if self.coordinator else False

    async def async_added_to_hass(self):
        """当实体添加到Home Assistant时调用"""
        await super().async_added_to_hass()
        # 初始状态设置为协调器的状态
        self._attr_available = self.coordinator.last_update_success if self.coordinator else False

# 以下所有传感器类保持不变，因为它们继承自基类，会自动获得device_info属性

class ZenongWaterBalanceSensor(ZenongWaterSensorBase):
    """账户余额传感器"""
    
    def __init__(self, coordinator, config_entry, account):
        """初始化传感器"""
        super().__init__(coordinator, config_entry, account)
        self._attr_name = "账户余额"
        self._attr_name_en = "Account balance"
        self._attr_native_unit_of_measurement = "元"
        self._attr_device_class = SensorDeviceClass.MONETARY
        self._attr_icon = "mdi:cash"
        self._attr_unique_id = f"zenong_water_{account}_balance"
    
    @property
    def native_value(self):
        """返回当前余额"""
        if self.coordinator.data:
            return self.coordinator.data.get("balance")
        return None

class ZenongWaterTotalUsageSensor(ZenongWaterSensorBase):
    """总用水量传感器"""
    
    def __init__(self, coordinator, config_entry, account):
        """初始化传感器"""
        super().__init__(coordinator, config_entry, account)
        self._attr_name = "总用水量"
        self._attr_name_en = "Total usage"
        self._attr_native_unit_of_measurement = "m³"
        self._attr_device_class = SensorDeviceClass.WATER
        self._attr_state_class = SensorStateClass.TOTAL_INCREASING
        self._attr_icon = "mdi:water"
        self._attr_unique_id = f"zenong_water_{account}_total_usage"
    
    @property
    def native_value(self):
        """返回总用水量"""
        if self.coordinator.data:
            return self.coordinator.data.get("total_usage")
        return None

class ZenongWaterPayableAmountSensor(ZenongWaterSensorBase):
    """应缴金额传感器"""
    
    def __init__(self, coordinator, config_entry, account):
        """初始化传感器"""
        super().__init__(coordinator, config_entry, account)
        self._attr_name = "应缴金额"
        self._attr_name_en = "Amount due"
        self._attr_native_unit_of_measurement = "元"
        self._attr_device_class = SensorDeviceClass.MONETARY
        self._attr_icon = "mdi:cash"
        self._attr_unique_id = f"zenong_water_{account}_payable_amount"
    
    @property
    def native_value(self):
        """返回应缴金额"""
        if self.coordinator.data:
            return self.coordinator.data.get("payable_amount")
        return None

class ZenongWaterLastMonthUsageSensor(ZenongWaterSensorBase):
    """上月用水量传感器"""
    
    def __init__(self, coordinator, config_entry, account):
        """初始化传感器"""
        super().__init__(coordinator, config_entry, account)
        self._attr_name = "上月用水量"
        self._attr_name_en = "Last month usage"
        self._attr_native_unit_of_measurement = "m³"
        self._attr_device_class = SensorDeviceClass.WATER
        self._attr_icon = "mdi:water"
        self._attr_unique_id = f"zenong_water_{account}_last_month_usage"
    
    @property
    def native_value(self):
        """返回上月用水量"""
        if self.coordinator.data:
            return self.coordinator.data.get("last_month_usage")
        return None

class ZenongWaterLastMonthFeeSensor(ZenongWaterSensorBase):
    """上月水费传感器"""
    
    def __init__(self, coordinator, config_entry, account):
        """初始化传感器"""
        super().__init__(coordinator, config_entry, account)
        self._attr_name = "上月水费"
        self._attr_name_en = "Last month bill"
        self._attr_native_unit_of_measurement = "元"
        self._attr_device_class = SensorDeviceClass.MONETARY
        self._attr_icon = "mdi:cash"
        self._attr_unique_id = f"zenong_water_{account}_last_month_fee"
    
    @property
    def native_value(self):
        """返回上月水费"""
        if self.coordinator.data:
            return self.coordinator.data.get("last_month_fee")
        return None

class ZenongWaterCurrentYearUsageSensor(ZenongWaterSensorBase):
    """年度用水量传感器"""
    
    def __init__(self, coordinator, config_entry, account):
        """初始化传感器"""
        super().__init__(coordinator, config_entry, account)
        self._attr_name = "年度用水量"
        self._attr_name_en = "This year usage"
        self._attr_native_unit_of_measurement = "m³"
        self._attr_device_class = SensorDeviceClass.WATER
        self._attr_icon = "mdi:water"
        self._attr_unique_id = f"zenong_water_{account}_current_year_usage"
    
    @property
    def native_value(self):
        """返回本年度用水量"""
        if self.coordinator.data:
            return self.coordinator.data.get("current_year_usage")
        return None

class ZenongWaterCurrentYearFeeSensor(ZenongWaterSensorBase):
    """年度水费传感器"""
    
    def __init__(self, coordinator, config_entry, account):
        """初始化传感器"""
        super().__init__(coordinator, config_entry, account)
        self._attr_name = "年度水费"
        self._attr_name_en = "This year bill"
        self._attr_native_unit_of_measurement = "元"
        self._attr_device_class = SensorDeviceClass.MONETARY
        self._attr_icon = "mdi:cash"
        self._attr_unique_id = f"zenong_water_{account}_current_year_fee"
    
    @property
    def native_value(self):
        """返回本年度水费"""
        if self.coordinator.data:
            return self.coordinator.data.get("current_year_fee")
        return None

class _ZenongWaterLastYearBase(ZenongWaterSensorBase):
    """「去年」类实体的公共逻辑：值是全年合计，点开看到 12 个月明细。"""

    _monthly_key = ""
    _unit_suffix = ""

    @property
    def native_value(self):
        """返回去年全年合计。"""
        if self.coordinator.data:
            return self.coordinator.data.get(self._total_key)
        return None

    @property
    def extra_state_attributes(self):
        """逐月明细。

        水厂接口支持回溯查询，这里把去年 12 个月全部列出；某个月确实
        取不到值时该项为 None，不会用 0 顶替。

        「逐月」是一条压缩成一行的全年速览，放在最前面：属性一多，
        更多信息弹窗里后面的项要滚动才能看到，这一条保证一眼能看全。
        """
        data = self.coordinator.data or {}
        year = data.get("last_year_label")
        monthly = data.get(self._monthly_key) or {}

        month_items = []
        for month in range(1, 13):
            value = monthly.get(f"{year}-{month:02d}") if year else None
            month_items.append((month, value))

        attrs = {}
        if year:
            attrs["年份"] = str(year)
        attrs["逐月"] = "  ".join(
            f"{month}月 —" if value is None else f"{month}月 {value:.2f}"
            for month, value in month_items
        )
        attrs["数据完整度"] = f"{len(monthly)}/12 个月"

        for month, value in month_items:
            label = f"{year}年{month}月" if year else f"{month}月"
            if value is None:
                attrs[label] = None
            elif self._unit_suffix:
                attrs[label] = f"{value:.2f} {self._unit_suffix}"
            else:
                attrs[label] = value

        if monthly:
            attrs["合计"] = (
                f"{round(sum(monthly.values()), 2):.2f} {self._unit_suffix}".strip()
            )
        return attrs


class ZenongWaterLastYearUsageSensor(_ZenongWaterLastYearBase):
    """去年用水量传感器：值为全年合计，点开可见每月用水量。"""

    _total_key = "last_year_usage"
    _monthly_key = "last_year_monthly_usage"
    _unit_suffix = "m³"

    def __init__(self, coordinator, config_entry, account):
        """初始化传感器"""
        super().__init__(coordinator, config_entry, account)
        self._attr_name = "去年用水量"
        self._attr_name_en = "Last year usage"
        self._attr_native_unit_of_measurement = "m³"
        self._attr_device_class = SensorDeviceClass.WATER
        self._attr_icon = "mdi:water"
        self._attr_unique_id = f"zenong_water_{account}_last_year_usage"


class ZenongWaterLastYearFeeSensor(_ZenongWaterLastYearBase):
    """去年水费传感器：值为全年合计，点开可见每月水费。"""

    _total_key = "last_year_fee"
    _monthly_key = "last_year_monthly_fee"
    _unit_suffix = "元"

    def __init__(self, coordinator, config_entry, account):
        """初始化传感器"""
        super().__init__(coordinator, config_entry, account)
        self._attr_name = "去年水费"
        self._attr_name_en = "Last year bill"
        self._attr_native_unit_of_measurement = "元"
        self._attr_device_class = SensorDeviceClass.MONETARY
        self._attr_icon = "mdi:cash"
        self._attr_unique_id = f"zenong_water_{account}_last_year_fee"


class ZenongWaterDailyUsageSensor(ZenongWaterSensorBase):
    """日用水量传感器"""

    def __init__(self, coordinator, config_entry, account):
        """初始化传感器"""
        super().__init__(coordinator, config_entry, account)
        self._attr_name = "日用水量"
        self._attr_name_en = "Daily usage"
        self._attr_native_unit_of_measurement = "m³"
        self._attr_device_class = SensorDeviceClass.WATER
        # 注意：新版 HA 只允许 last_reset 搭配 TOTAL，不允许 MEASUREMENT
        self._attr_state_class = SensorStateClass.TOTAL
        self._attr_icon = "mdi:water"
        self._attr_unique_id = f"zenong_water_{account}_daily_usage"

    @property
    def native_value(self):
        """返回日用水量"""
        if self.coordinator.data:
            return self.coordinator.data.get("daily_usage")
        return None

    @property
    def extra_state_attributes(self):
        """日期字段与水厂服务号保持一致（抄表当天），用水日放属性里。

        水表每天 04:57 抄一次，接口返回的时间戳是抄表时刻。11-02 04:57
        读到的 0.2 m³ 是 11-01 04:57 → 11-02 04:57 的用量，也就是 11-01
        那天的水。所以「用水日期」比「日用水量日期」早一天。
        """
        data = self.coordinator.data or {}
        read_at = data.get("daily_usage_read_at")
        water_date = data.get("daily_usage_water_date")

        attrs = {}
        if water_date:
            attrs["用水日期"] = water_date
        if read_at:
            attrs["抄表时间"] = read_at
            attrs["统计区间"] = f"前一日 04:57 → {read_at[:10]} 04:57"
        return attrs

    @property
    def last_reset(self):
        """返回计数器上次重置时间（能源面板必需）。

        日用水量是按天清零的计量值，last_reset 取"日用水量日期"当天零点，
        日期变化时 last_reset 随之更新，Home Assistant 据此正确统计能耗。
        """
        if self.coordinator.data:
            date_str = self.coordinator.data.get("daily_usage_date")
            if date_str:
                try:
                    reset_date = datetime.strptime(date_str, "%Y-%m-%d").date()
                    return datetime.combine(
                        reset_date,
                        datetime.min.time(),
                        tzinfo=dt_util.DEFAULT_TIME_ZONE,
                    )
                except (ValueError, TypeError):
                    return None
        return None

class ZenongWaterDailyUsageDateSensor(ZenongWaterSensorBase):
    """日用水量日期传感器"""
    
    def __init__(self, coordinator, config_entry, account):
        """初始化传感器"""
        super().__init__(coordinator, config_entry, account)
        self._attr_name = "日用水量日期"
        self._attr_name_en = "Daily usage date"
        self._attr_device_class = SensorDeviceClass.DATE
        self._attr_icon = "mdi:calendar"
        self._attr_unique_id = f"zenong_water_{account}_daily_usage_date"
    
    @property
    def native_value(self):
        """返回日用水量日期"""
        if self.coordinator.data:
            date_str = self.coordinator.data.get("daily_usage_date", "")
            if date_str:
                # 将字符串日期转换为datetime.date对象
                from datetime import datetime
                try:
                    return datetime.strptime(date_str, "%Y-%m-%d").date()
                except ValueError:
                    return None
        return None

# 新增的抄表相关传感器

class ZenongWaterCurrentMeterReadingSensor(ZenongWaterSensorBase):
    """本次抄表读数传感器"""
    
    def __init__(self, coordinator, config_entry, account):
        """初始化传感器"""
        super().__init__(coordinator, config_entry, account)
        self._attr_name = "本次抄表读数"
        self._attr_name_en = "Current meter reading"
        self._attr_native_unit_of_measurement = "m³"
        self._attr_device_class = SensorDeviceClass.WATER
        self._attr_state_class = SensorStateClass.TOTAL_INCREASING
        self._attr_icon = "mdi:counter"
        self._attr_unique_id = f"zenong_water_{account}_current_meter_reading"
    
    @property
    def native_value(self):
        """返回本次抄表读数"""
        if self.coordinator.data:
            return self.coordinator.data.get("current_meter_reading")
        return None

class ZenongWaterCurrentMeterDateSensor(ZenongWaterSensorBase):
    """本次抄表日期传感器"""
    
    def __init__(self, coordinator, config_entry, account):
        """初始化传感器"""
        super().__init__(coordinator, config_entry, account)
        self._attr_name = "本次抄表日期"
        self._attr_name_en = "Current meter date"
        self._attr_device_class = SensorDeviceClass.DATE
        self._attr_icon = "mdi:calendar"
        self._attr_unique_id = f"zenong_water_{account}_current_meter_date"
    
    @property
    def native_value(self):
        """返回本次抄表日期"""
        if self.coordinator.data:
            date_str = self.coordinator.data.get("current_meter_date", "")
            if date_str:
                # 将字符串日期转换为datetime.date对象
                from datetime import datetime
                try:
                    return datetime.strptime(date_str, "%Y-%m-%d").date()
                except ValueError:
                    return None
        return None

class ZenongWaterLastMeterReadingSensor(ZenongWaterSensorBase):
    """上次抄表读数传感器"""
    
    def __init__(self, coordinator, config_entry, account):
        """初始化传感器"""
        super().__init__(coordinator, config_entry, account)
        self._attr_name = "上次抄表读数"
        self._attr_name_en = "Previous meter reading"
        self._attr_native_unit_of_measurement = "m³"
        self._attr_device_class = SensorDeviceClass.WATER
        self._attr_state_class = SensorStateClass.TOTAL_INCREASING
        self._attr_icon = "mdi:counter"
        self._attr_unique_id = f"zenong_water_{account}_last_meter_reading"
    
    @property
    def native_value(self):
        """返回上次抄表读数"""
        if self.coordinator.data:
            return self.coordinator.data.get("last_meter_reading")
        return None

class ZenongWaterLastMeterDateSensor(ZenongWaterSensorBase):
    """上次抄表日期传感器"""

    def __init__(self, coordinator, config_entry, account):
        """初始化传感器"""
        super().__init__(coordinator, config_entry, account)
        self._attr_name = "上次抄表日期"
        self._attr_name_en = "Previous meter date"
        self._attr_device_class = SensorDeviceClass.DATE
        self._attr_icon = "mdi:calendar"
        self._attr_unique_id = f"zenong_water_{account}_last_meter_date"

    @property
    def native_value(self):
        """返回上次抄表日期"""
        if self.coordinator.data:
            date_str = self.coordinator.data.get("last_meter_date", "")
            if date_str:
                # 将字符串日期转换为datetime.date对象
                from datetime import datetime
                try:
                    return datetime.strptime(date_str, "%Y-%m-%d").date()
                except ValueError:
                    return None
        return None

class ZenongWaterLastPayAmountSensor(ZenongWaterSensorBase):
    """上次缴费金额传感器"""

    def __init__(self, coordinator, config_entry, account):
        """初始化传感器"""
        super().__init__(coordinator, config_entry, account)
        self._attr_name = "上次缴费金额"
        self._attr_name_en = "Last payment amount"
        self._attr_native_unit_of_measurement = "元"
        self._attr_device_class = SensorDeviceClass.MONETARY
        # 缴费金额是离散事件值，不设 state_class，不参与长期统计
        self._attr_icon = "mdi:cash-plus"
        self._attr_unique_id = f"zenong_water_{account}_last_pay_amount"

    @property
    def native_value(self):
        """返回上次缴费金额"""
        if self.coordinator.data:
            return self.coordinator.data.get("last_pay_amount")
        return None

    @property
    def extra_state_attributes(self):
        """缴费时间、渠道与冲红状态。"""
        data = self.coordinator.data or {}
        attrs = {}
        if data.get("last_pay_time"):
            attrs["缴费时间"] = data.get("last_pay_time")
        if data.get("last_pay_channel"):
            attrs["缴费渠道"] = data.get("last_pay_channel")
        if data.get("last_pay_refund"):
            attrs["冲红状态"] = data.get("last_pay_refund")
        return attrs

class ZenongWaterLastPayTimeSensor(ZenongWaterSensorBase):
    """上次缴费时间传感器"""

    def __init__(self, coordinator, config_entry, account):
        """初始化传感器"""
        super().__init__(coordinator, config_entry, account)
        self._attr_name = "上次缴费时间"
        self._attr_name_en = "Last payment time"
        self._attr_device_class = SensorDeviceClass.TIMESTAMP
        self._attr_icon = "mdi:clock-outline"
        self._attr_unique_id = f"zenong_water_{account}_last_pay_time"

    @property
    def native_value(self):
        """返回上次缴费时间（带时区的 datetime）。"""
        if self.coordinator.data:
            raw = self.coordinator.data.get("last_pay_time")
            if raw:
                try:
                    value = datetime.strptime(str(raw), "%Y-%m-%d %H:%M:%S")
                    return value.replace(tzinfo=dt_util.DEFAULT_TIME_ZONE)
                except (ValueError, TypeError):
                    return None
        return None

class ZenongWaterBillStateSensor(ZenongWaterSensorBase):
    """账单缴费状态传感器（最新一期账单是否已缴）"""

    def __init__(self, coordinator, config_entry, account):
        """初始化传感器"""
        super().__init__(coordinator, config_entry, account)
        self._attr_name = "账单缴费状态"
        self._attr_name_en = "Bill payment status"
        self._attr_icon = "mdi:receipt-text-check"
        self._attr_unique_id = f"zenong_water_{account}_bill_state"

    @property
    def native_value(self):
        """返回最新一期账单的缴费状态（未缴费/已缴费）。"""
        if self.coordinator.data:
            return self.coordinator.data.get("latest_bill_state")
        return None

    @property
    def extra_state_attributes(self):
        """账期、金额与水费流水号。"""
        data = self.coordinator.data or {}
        attrs = {}
        if data.get("latest_bill_period"):
            attrs["账期"] = data.get("latest_bill_period")
        if data.get("latest_bill_fee") is not None:
            attrs["账单金额"] = f"{data.get('latest_bill_fee'):.2f} 元"
        if data.get("latest_bill_feeseq"):
            attrs["水费流水号"] = data.get("latest_bill_feeseq")
        return attrs

class ZenongWaterUnitPriceSensor(ZenongWaterSensorBase):
    """当前水价传感器（最近一期账单的实际单价）"""

    def __init__(self, coordinator, config_entry, account):
        """初始化传感器"""
        super().__init__(coordinator, config_entry, account)
        self._attr_name = "当前水价"
        self._attr_name_en = "Current water price"
        self._attr_native_unit_of_measurement = "元/m³"
        self._attr_icon = "mdi:water-percent"
        self._attr_unique_id = f"zenong_water_{account}_unit_price"

    @property
    def native_value(self):
        """返回水价 = 最近账单基本水费 ÷ 用水量。"""
        if self.coordinator.data:
            return self.coordinator.data.get("unit_price")
        return None

    @property
    def extra_state_attributes(self):
        """水价构成与账单明细。"""
        data = self.coordinator.data or {}
        detail = data.get("bill_detail") or {}
        attrs = {}
        if data.get("price_plan"):
            attrs["计价方式"] = data.get("price_plan")
        if detail.get("base_fee") is not None:
            attrs["基本水费"] = f"{detail.get('base_fee'):.2f} 元"
        if detail.get("surcharge") is not None:
            attrs["附加费"] = f"{detail.get('surcharge'):.2f} 元"
        if detail.get("sewage") is not None:
            attrs["污水处理费"] = f"{detail.get('sewage'):.2f} 元"
        if detail.get("usage") is not None:
            attrs["账期用水量"] = f"{detail.get('usage'):.2f} m³"
        if detail.get("prev_read") is not None:
            attrs["上期读数"] = f"{detail.get('prev_read'):.2f} m³"
        if detail.get("curr_read") is not None:
            attrs["本期读数"] = f"{detail.get('curr_read'):.2f} m³"
        if detail.get("freeze_time"):
            attrs["抄表冻结时间"] = detail.get("freeze_time")
        return attrs

class ZenongWaterAccountInfoSensor(ZenongWaterSensorBase):
    """账户信息传感器（诊断类：户名/地址/网点/表号）"""

    def __init__(self, coordinator, config_entry, account):
        """初始化传感器"""
        super().__init__(coordinator, config_entry, account)
        self._attr_name = "账户信息"
        self._attr_name_en = "Account info"
        self._attr_entity_category = EntityCategory.DIAGNOSTIC
        self._attr_icon = "mdi:account-details"
        self._attr_unique_id = f"zenong_water_{account}_account_info"

    @property
    def native_value(self):
        """返回户名。"""
        if self.coordinator.data:
            return self.coordinator.data.get("username")
        return None

    @property
    def extra_state_attributes(self):
        """户号、地址、营业网点与水表编号。"""
        data = self.coordinator.data or {}
        attrs = {"户号": self._account}
        if data.get("address"):
            attrs["地址"] = data.get("address")
        if data.get("branch"):
            attrs["营业网点"] = data.get("branch")
        if data.get("electronno"):
            attrs["水表编号"] = data.get("electronno")
        return attrs
