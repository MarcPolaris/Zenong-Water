import logging
from datetime import datetime
from homeassistant.components.sensor import (
    SensorEntity,
    SensorDeviceClass,
    SensorStateClass,
)
from homeassistant.helpers.entity import Entity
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
    def device_info(self) -> DeviceInfo:
        """返回设备信息 - 让所有传感器关联到同一个设备"""
        return DeviceInfo(
            identifiers={(DOMAIN, self._config_entry.entry_id)},  # 使用配置条目ID作为设备标识符
            manufacturer="北辰",
            name="物联网水表",  # 设备名称
            model="LXSY-15",
        )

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

class ZenongWaterLastYearUsageSensor(ZenongWaterSensorBase):
    """去年窗口内水量传感器（受接口 12 个月窗口限制，非全年合计）"""
    
    def __init__(self, coordinator, config_entry, account):
        """初始化传感器"""
        super().__init__(coordinator, config_entry, account)
        self._attr_name = "去年窗口内水量（不完整）"
        self._attr_native_unit_of_measurement = "m³"
        self._attr_device_class = SensorDeviceClass.WATER
        self._attr_icon = "mdi:water"
        self._attr_unique_id = f"zenong_water_{account}_last_year_usage"
    
    @property
    def native_value(self):
        """返回去年窗口内水量"""
        if self.coordinator.data:
            return self.coordinator.data.get("last_year_usage")
        return None

    @property
    def extra_state_attributes(self):
        """如实说明这个数字为什么不等于去年全年。"""
        months = []
        if self.coordinator.data:
            months = self.coordinator.data.get("last_year_months") or []
        return {
            "说明": "水厂接口只保留最近 12 个月且滚动覆盖，此值仅含窗口内仍在的去年月份，不是全年合计。",
            "包含月份": "、".join(months) if months else "无",
            "月份数": len(months),
        }


class ZenongWaterLastYearFeeSensor(ZenongWaterSensorBase):
    """去年窗口内水费传感器（受接口 12 个月窗口限制，非全年合计）"""
    
    def __init__(self, coordinator, config_entry, account):
        """初始化传感器"""
        super().__init__(coordinator, config_entry, account)
        self._attr_name = "去年窗口内水费（不完整）"
        self._attr_native_unit_of_measurement = "元"
        self._attr_device_class = SensorDeviceClass.MONETARY
        self._attr_icon = "mdi:cash"
        self._attr_unique_id = f"zenong_water_{account}_last_year_fee"
    
    @property
    def native_value(self):
        """返回去年窗口内水费"""
        if self.coordinator.data:
            return self.coordinator.data.get("last_year_fee")
        return None

    @property
    def extra_state_attributes(self):
        """如实说明这个数字为什么不等于去年全年。"""
        months = []
        if self.coordinator.data:
            months = self.coordinator.data.get("last_year_months") or []
        return {
            "说明": "水厂接口只保留最近 12 个月且滚动覆盖，此值仅含窗口内仍在的去年月份，不是全年合计。",
            "包含月份": "、".join(months) if months else "无",
            "月份数": len(months),
        }


class ZenongWaterDailyUsageSensor(ZenongWaterSensorBase):
    """日用水量传感器"""

    def __init__(self, coordinator, config_entry, account):
        """初始化传感器"""
        super().__init__(coordinator, config_entry, account)
        self._attr_name = "日用水量"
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
