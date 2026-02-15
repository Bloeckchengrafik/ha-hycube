from typing import TypedDict

from homeassistant import config_entries
import voluptuous as vol

from .api import HycubeApi, HycubeAuthenticationException
from .const import DOMAIN

class UserLoginInfo(TypedDict):
    username: str
    password: str
    plant_id: int


async def _validate_credentials(user_input: UserLoginInfo) -> str | None:
    # Needed for UI errors on unexpected errors
    # noinspection PyBroadException
    try:
        api = await HycubeApi.login(user_input["username"], user_input["password"], user_input["plant_id"])
        async with api:
            if await api.plant_info() is None:
                return "no_plant"
    except HycubeAuthenticationException:
        return "auth"
    except Exception as e:
        print(e)
        return "unknown"

    return None


class LoginConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Login Config Flow"""
    VERSION = 1
    MINOR_VERSION = 1

    async def async_step_user(self, user_input: UserLoginInfo | None = None):
        errors = {}
        if user_input is not None:
            result = await _validate_credentials(user_input)
            if result is None:
                await self.async_set_unique_id(str(user_input["plant_id"]))
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=f"Plant {user_input["plant_id"]}",
                    data=user_input
                )
            else:
                errors["base"] = result

        default_username = ""
        default_password = ""
        default_plant_id = 0
        if user_input is not None:
            default_username = user_input["username"]
            default_password = user_input["password"]
            default_plant_id = user_input["plant_id"]

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema({
                vol.Required("username", default=default_username): str,
                vol.Required("password", default=default_password): str,
                vol.Required("plant_id", default=default_plant_id): int,
            }),
            errors=errors,
        )