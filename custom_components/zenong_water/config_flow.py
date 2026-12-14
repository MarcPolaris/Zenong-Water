"""泽农供水配置流：首次添加、重新认证、修改账户。"""
from __future__ import annotations

import logging

import aiohttp
import voluptuous as vol

from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
)

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

# 与 __init__.py 的轮询根地址保持一致（水厂接口全站明文 HTTP、无鉴权，
# account 等同于密码）。这里只用来「填表时探一下账号是否存在」。
API_BASE = "http://adowater.com/ewisdom/dongzhi/"
_PROBE_TIMEOUT = aiohttp.ClientTimeout(total=15)

_PROBE_HEADERS = {
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
    "Origin": "http://adowater.com",
    "Referer": "http://adowater.com/palm-life/",
    "X-Requested-With": "XMLHttpRequest",
}

ACCOUNT_SCHEMA = vol.Schema(
    {
        vol.Required("account"): str,
        vol.Required("autoaccount"): str,
    }
)


async def async_probe_account(hass, account: str) -> str | None:
    """确认账号在厂端存在；返回 errors 的键，None 表示通过。

    只调最基础的账户信息接口：账号填错时立刻报错，而不是等集成装好之后
    所有实体一直「未知」。
    """
    session = async_get_clientsession(hass)
    try:
        async with session.post(
            f"{API_BASE}getUserByAccount",
            headers=_PROBE_HEADERS,
            data={"account": account},
            timeout=_PROBE_TIMEOUT,
        ) as response:
            if response.status != 200:
                return "cannot_connect"
            payload = await response.json(content_type=None)
    except (TimeoutError, aiohttp.ClientError) as err:
        _LOGGER.debug("账号校验连不上水厂接口: %s", err)
        return "cannot_connect"
    except ValueError as err:
        _LOGGER.debug("账号校验返回的不是 JSON: %s", err)
        return "unknown"

    if not isinstance(payload, dict):
        return "unknown"
    if payload.get("head", {}).get("result") != "true":
        return "invalid_account"
    body = payload.get("body")
    if not isinstance(body, dict) or not body:
        return "invalid_account"
    return None


def _clean(user_input: dict) -> tuple[str, str]:
    return (
        str(user_input.get("account") or "").strip(),
        str(user_input.get("autoaccount") or "").strip(),
    )


class ZenongWaterConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """处理泽农供水配置流的类"""

    VERSION = 1

    async def async_step_user(self, user_input=None):
        """处理用户初始步骤"""
        errors: dict[str, str] = {}

        if user_input is not None:
            account, autoaccount = _clean(user_input)
            if not account or not autoaccount:
                errors["base"] = "invalid_account"
            else:
                await self.async_set_unique_id(f"{account}_{autoaccount}")
                self._abort_if_unique_id_configured()
                error = await async_probe_account(self.hass, account)
                if error:
                    errors["base"] = error
                else:
                    return self.async_create_entry(
                        title=f"泽农供水 - {account}",
                        data={"account": account, "autoaccount": autoaccount},
                    )

        return self.async_show_form(
            step_id="user",
            data_schema=ACCOUNT_SCHEMA,
            errors=errors,
        )

    async def async_step_reauth(self, entry_data: dict | None = None):
        """账号失效时由内核拉起重新认证。"""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input=None):
        """重新输入账号并确认仍可读取。"""
        entry = self._get_reauth_entry()
        errors: dict[str, str] = {}

        if user_input is not None:
            account, autoaccount = _clean(user_input)
            if not account or not autoaccount:
                errors["base"] = "invalid_account"
            else:
                error = await async_probe_account(self.hass, account)
                if error:
                    errors["base"] = error
                else:
                    return self.async_update_reload_and_abort(
                        entry,
                        unique_id=f"{account}_{autoaccount}",
                        title=f"泽农供水 - {account}",
                        data={"account": account, "autoaccount": autoaccount},
                    )

        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=self.add_suggested_values_to_schema(
                ACCOUNT_SCHEMA, {**entry.data, **(user_input or {})}
            ),
            errors=errors,
            description_placeholders={"account": entry.data.get("account", "")},
        )

    async def async_step_reconfigure(self, user_input=None):
        """用户主动修改绑定的账号（换户号 / 填错重填）。"""
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}

        if user_input is not None:
            account, autoaccount = _clean(user_input)
            if not account or not autoaccount:
                errors["base"] = "invalid_account"
            else:
                error = await async_probe_account(self.hass, account)
                if error:
                    errors["base"] = error
                else:
                    return self.async_update_reload_and_abort(
                        entry,
                        unique_id=f"{account}_{autoaccount}",
                        title=f"泽农供水 - {account}",
                        data={"account": account, "autoaccount": autoaccount},
                    )

        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(
                ACCOUNT_SCHEMA, {**entry.data, **(user_input or {})}
            ),
            errors=errors,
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
            data_schema=vol.Schema(
                {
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
                }
            ),
        )
