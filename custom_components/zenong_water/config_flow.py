import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers.selector import (
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
)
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
        """获取选项流处理器

        OptionsFlow 从 2024.10 起自己从 flow 上下文里取 config_entry，
        构造函数不再需要（也不应该）传参数。
        """
        return ZenongWaterOptionsFlowHandler()

class ZenongWaterOptionsFlowHandler(config_entries.OptionsFlow):
    """处理泽农供水选项流。

    用 config_entries.OptionsFlow：OptionsFlowWithConfigEntry 已在内核标注
    "being phased out",只在 custom integration 里做了兼容，不再推荐使用。
    选项统一通过 self.config_entry 取（在 async_step_* 里可用）。
    """

    async def async_step_init(self, user_input=None):
        """管理选项：轮询间隔"""
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)

        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema({
                vol.Required(
                    "update_interval",
                    default=self.config_entry.options.get("update_interval", 6),
                ): NumberSelector(
                    NumberSelectorConfig(
                        min=1,
                        max=24,
                        step=1,
                        mode=NumberSelectorMode.BOX,
                        unit_of_measurement="小时",
                    )
                ),
            }),
        )
