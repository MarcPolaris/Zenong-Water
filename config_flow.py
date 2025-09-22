import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback
from .const import DOMAIN

class ZenongWaterConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """处理泽农供水配置流的类"""
    
    VERSION = 1

    async def async_step_user(self, user_input=None):
        """处理用户初始步骤"""
        errors = {}
        
        if user_input is not None:
            # 验证输入
            if not user_input.get("account") or not user_input.get("autoaccount"):
                errors["base"] = "invalid_account"
            else:
                # 检查是否已配置
                await self.async_set_unique_id(
                    f"{user_input['account']}_{user_input['autoaccount']}"
                )
                self._abort_if_unique_id_configured()
                
                # 创建配置条目
                return self.async_create_entry(
                    title=f"泽农供水 - {user_input['account']}",
                    data=user_input
                )
        
        # 显示表单
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema({
                vol.Required("account"): str,
                vol.Required("autoaccount"): str,
            }),
            errors=errors
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        """获取选项流处理器 - 使用新的推荐方法"""
        return ZenongWaterOptionsFlowHandler(config_entry)

class ZenongWaterOptionsFlowHandler(config_entries.OptionsFlow):
    """处理泽农供水选项流的类 - 使用新的推荐命名"""
    
    def __init__(self, config_entry: config_entries.ConfigEntry):
        """初始化"""
        self.config_entry = config_entry

    async def async_step_init(self, user_input=None):
        """管理选项"""
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)
            
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema({
                vol.Optional(
                    "update_interval",
                    default=self.config_entry.options.get("update_interval", 24)
                ): int,
            })
        )
