"""One form for the setup and for later changes."""
from __future__ import annotations

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, OptionsFlow
from homeassistant.core import callback
from homeassistant.helpers import selector as s
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .cloud import Cloud, CloudConflict, CloudDenied, CloudError
from .const import (
    CONF_ASLEEP, CONF_AWAY, CONF_BUCKET, CONF_CLOSED, CONF_DAYS, CONF_DOOR, CONF_ENDPOINT, CONF_ENTRY, CONF_HOME, CONF_KEY, CONF_MOTION, CONF_RECORD, CONF_SECRET, CONF_SIZE,
    CONF_WATCHED, DEFAULTS, DOMAIN, LISTS,
)


def _entity(domain, many: bool = False, device_class=None):
    filters = {"domain": domain}
    if device_class:
        filters["device_class"] = device_class
    return s.EntitySelector(s.EntitySelectorConfig(filter=[filters], multiple=many))


def _number(low: int, high: int, unit: str):
    return s.NumberSelector(s.NumberSelectorConfig(min=low, max=high, step=1, unit_of_measurement=unit, mode=s.NumberSelectorMode.BOX))


def schema() -> vol.Schema:
    return vol.Schema({
        vol.Required(CONF_HOME): _entity(["input_boolean", "binary_sensor"]),
        vol.Required(CONF_DOOR): _entity("binary_sensor", device_class=["door", "opening"]),
        vol.Required(CONF_ENTRY): _entity("camera"),
        vol.Optional(CONF_AWAY): _entity("camera", True),
        vol.Optional(CONF_CLOSED): _entity("binary_sensor", True),
        vol.Optional(CONF_MOTION): _entity("binary_sensor", True, ["motion", "occupancy", "presence"]),
        vol.Optional(CONF_ASLEEP): _entity("binary_sensor", True),
        vol.Optional(CONF_WATCHED): _entity(["switch", "binary_sensor"], True),
        vol.Required(CONF_DAYS, default=DEFAULTS[CONF_DAYS]): _number(1, 60, "days"),
        vol.Required(CONF_SIZE, default=DEFAULTS[CONF_SIZE]): _number(100, 100000, "MB"),
        vol.Required(CONF_RECORD, default=DEFAULTS[CONF_RECORD]): _number(1, 120, "min"),
    })


def _clean(data: dict) -> dict:
    """An emptied field is missing in the answer. It has to replace the old list."""
    return {**{key: [] for key in LISTS}, **data}


class HomeActivityConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input=None):
        if user_input is not None:
            return self.async_create_entry(title="Home Activity", data={}, options=_clean(user_input))
        return self.async_show_form(step_id="user", data_schema=schema())

    async def async_step_reconfigure(self, user_input=None):
        """The cloud. Without an address the photos stay on this disk."""
        entry, errors = self._get_reconfigure_entry(), {}
        if user_input is not None:
            data = {key: str(user_input.get(key) or "").strip() for key in (CONF_ENDPOINT, CONF_BUCKET, CONF_KEY, CONF_SECRET)}
            if not data[CONF_ENDPOINT]:
                return self.async_update_reload_and_abort(entry, data={})
            # The secret is never shown again. An empty field keeps it
            data[CONF_SECRET] = data[CONF_SECRET] or entry.data.get(CONF_SECRET, "")
            if not (error := await self._try(data)):
                return self.async_update_reload_and_abort(entry, data=data)
            errors["base"] = error
        old = user_input or entry.data
        text = s.TextSelector()
        form = vol.Schema({
            vol.Optional(CONF_ENDPOINT): text, vol.Optional(CONF_BUCKET): text, vol.Optional(CONF_KEY): text,
            vol.Optional(CONF_SECRET): s.TextSelector(s.TextSelectorConfig(type=s.TextSelectorType.PASSWORD)),
        })
        shown = {key: value for key, value in old.items() if key != CONF_SECRET}
        return self.async_show_form(step_id="reconfigure", data_schema=self.add_suggested_values_to_schema(form, shown), errors=errors)

    async def _try(self, data: dict) -> str | None:
        """Writes one small file and looks whether it is there."""
        if not all(data.values()):
            return "incomplete"
        try:
            await Cloud(async_get_clientsession(self.hass), *(data[key] for key in (CONF_ENDPOINT, CONF_BUCKET, CONF_KEY, CONF_SECRET))).put("test.txt", b"Home Activity can write here.\n", 20)
        except ValueError:
            return "bad_endpoint"
        except CloudConflict:
            return None
        except CloudDenied:
            return "denied"
        except CloudError:
            return "no_answer"
        return None

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return HomeActivityOptions()


class HomeActivityOptions(OptionsFlow):
    async def async_step_init(self, user_input=None):
        if user_input is not None:
            return self.async_create_entry(data=_clean(user_input))
        return self.async_show_form(step_id="init", data_schema=self.add_suggested_values_to_schema(schema(), self.config_entry.options))
