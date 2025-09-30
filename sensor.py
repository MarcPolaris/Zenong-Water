import logging
from homeassistant.components.sensor import (
    SensorEntity,
    SensorDeviceClass,
    SensorStateClass,
)
from homeassistant.helpers.entity import Entity
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.helpers.entity import DeviceInfo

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
    ]
    
    async_add_entities(sensors, True)

class ZenongWaterSensorBase(CoordinatorEntity, SensorEntity):
    """泽农供水传感器基类 - 使用 CoordinatorEntity"""

    def __init__(self, coordinator, config_entry, account):
        """初始化传感器"""
        super().__init__(coordinator)
        self._config_entry = config_entry
        self._account = account
        self._attr_available = False  # 初始状态为不可用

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
        self._attr_name = "泽农供水账户余额"
        self._attr_native_unit_of_measurement = "元"
        self._attr_device_class = SensorDeviceClass.MONETARY
        self._attr_icon = "mdi:cash"
        self._attr_unique_id = f"zenong_water_{account}_balance"
    
    @property
    def native_value(self):
        """返回当前余额"""
        if self.coordinator.data:
            return self.coordinator.data.get("balance", 0)
        return 0

class ZenongWaterTotalUsageSensor(ZenongWaterSensorBase):
    """总用水量传感器"""
    
    def __init__(self, coordinator, config_entry, account):
        """初始化传感器"""
        super().__init__(coordinator, config_entry, account)
        self._attr_name = "泽农供水总用水量"
        self._attr_native_unit_of_measurement = "m³"
        self._attr_device_class = SensorDeviceClass.WATER
        self._attr_state_class = SensorStateClass.TOTAL_INCREASING
        self._attr_icon = "mdi:water"
        self._attr_unique_id = f"zenong_water_{account}_total_usage"
    
    @property
    def native_value(self):
        """返回总用水量"""
        if self.coordinator.data:
            return self.coordinator.data.get("total_usage", 0)
        return 0

class ZenongWaterPayableAmountSensor(ZenongWaterSensorBase):
    """应缴金额传感器"""
    
    def __init__(self, coordinator, config_entry, account):
        """初始化传感器"""
        super().__init__(coordinator, config_entry, account)
        self._attr_name = "泽农供水应缴金额"
        self._attr_native_unit_of_measurement = "元"
        self._attr_device_class = SensorDeviceClass.MONETARY
        self._attr_icon = "mdi:cash"
        self._attr_unique_id = f"zenong_water_{account}_payable_amount"
    
    @property
    def native_value(self):
        """返回应缴金额"""
        if self.coordinator.data:
            return self.coordinator.data.get("payable_amount", 0)
        return 0

class ZenongWaterLastMonthUsageSensor(ZenongWaterSensorBase):
    """上月用水量传感器"""
    
    def __init__(self, coordinator, config_entry, account):
        """初始化传感器"""
        super().__init__(coordinator, config_entry, account)
        self._attr_name = "泽农供水上月用水量"
        self._attr_native_unit_of_measurement = "m³"
        self._attr_device_class = SensorDeviceClass.WATER
        self._attr_icon = "mdi:water"
        self._attr_unique_id = f"zenong_water_{account}_last_month_usage"
    
    @property
    def native_value(self):
        """返回上月用水量"""
        if self.coordinator.data:
            return self.coordinator.data.get("last_month_usage", 0)
        return 0

class ZenongWaterLastMonthFeeSensor(ZenongWaterSensorBase):
    """上月水费传感器"""
    
    def __init__(self, coordinator, config_entry, account):
        """初始化传感器"""
        super().__init__(coordinator, config_entry, account)
        self._attr_name = "泽农供水上月水费"
        self._attr_native_unit_of_measurement = "元"
        self._attr_device_class = SensorDeviceClass.MONETARY
        self._attr_icon = "mdi:cash"
        self._attr_unique_id = f"zenong_water_{account}_last_month_fee"
    
    @property
    def native_value(self):
        """返回上月水费"""
        if self.coordinator.data:
            return self.coordinator.data.get("last_month_fee", 0)
        return 0

class ZenongWaterCurrentYearUsageSensor(ZenongWaterSensorBase):
    """年度用水量传感器"""
    
    def __init__(self, coordinator, config_entry, account):
        """初始化传感器"""
        super().__init__(coordinator, config_entry, account)
        self._attr_name = "泽农供水年度用水量"
        self._attr_native_unit_of_measurement = "m³"
        self._attr_device_class = SensorDeviceClass.WATER
        self._attr_icon = "mdi:water"
        self._attr_unique_id = f"zenong_water_{account}_current_year_usage"
    
    @property
    def native_value(self):
        """返回本年度用水量"""
        if self.coordinator.data:
            return self.coordinator.data.get("current_year_usage", 0)
        return 0

class ZenongWaterCurrentYearFeeSensor(ZenongWaterSensorBase):
    """年度水费传感器"""
    
    def __init__(self, coordinator, config_entry, account):
        """初始化传感器"""
        super().__init__(coordinator, config_entry, account)
        self._attr_name = "泽农供水年度水费"
        self._attr_native_unit_of_measurement = "元"
        self._attr_device_class = SensorDeviceClass.MONETARY
        self._attr_icon = "mdi:cash"
        self._attr_unique_id = f"zenong_water_{account}_current_year_fee"
    
    @property
    def native_value(self):
        """返回本年度水费"""
        if self.coordinator.data:
            return self.coordinator.data.get("current_year_fee", 0)
        return 0

class ZenongWaterLastYearUsageSensor(ZenongWaterSensorBase):
    """去年总水量传感器"""
    
    def __init__(self, coordinator, config_entry, account):
        """初始化传感器"""
        super().__init__(coordinator, config_entry, account)
        self._attr_name = "泽农供水去年总水量"
        self._attr_native_unit_of_measurement = "m³"
        self._attr_device_class = SensorDeviceClass.WATER
        self._attr_icon = "mdi:water"
        self._attr_unique_id = f"zenong_water_{account}_last_year_usage"
    
    @property
    def native_value(self):
        """返回去年总水量"""
        if self.coordinator.data:
            return self.coordinator.data.get("last_year_usage", 0)
        return 0

class ZenongWaterLastYearFeeSensor(ZenongWaterSensorBase):
    """去年总水费传感器"""
    
    def __init__(self, coordinator, config_entry, account):
        """初始化传感器"""
        super().__init__(coordinator, config_entry, account)
        self._attr_name = "泽农供水去年总水费"
        self._attr_native_unit_of_measurement = "元"
        self._attr_device_class = SensorDeviceClass.MONETARY
        self._attr_icon = "mdi:cash"
        self._attr_unique_id = f"zenong_water_{account}_last_year_fee"
    
    @property
    def native_value(self):
        """返回去年总水费"""
        if self.coordinator.data:
            return self.coordinator.data.get("last_year_fee", 0)
        return 0

class ZenongWaterDailyUsageSensor(ZenongWaterSensorBase):
    """日用水量传感器"""
    
    def __init__(self, coordinator, config_entry, account):
        """初始化传感器"""
        super().__init__(coordinator, config_entry, account)
        self._attr_name = "泽农供水日用水量"
        self._attr_native_unit_of_measurement = "m³"
        self._attr_device_class = SensorDeviceClass.WATER
        self._attr_state_class = SensorStateClass.MEASUREMENT
        self._attr_icon = "mdi:water"
        self._attr_unique_id = f"zenong_water_{account}_daily_usage"
    
    @property
    def native_value(self):
        """返回日用水量"""
        if self.coordinator.data:
            return self.coordinator.data.get("daily_usage", 0)
        return 0
