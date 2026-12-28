"""One form for the setup and for later changes."""
from __future__ import annotations

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, OptionsFlow
from homeassistant.core import callback
from homeassistant.helpers import selector as s

from .const import (
    CONF_ASLEEP, CONF_AWAY, CONF_CLOSED, CONF_DAYS, CONF_DOOR, CONF_ENTRY, CONF_HOME, CONF_MOTION, CONF_RECORD, CONF_SIZE,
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

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return HomeActivityOptions()


class HomeActivityOptions(OptionsFlow):
    async def async_step_init(self, user_input=None):
        if user_input is not None:
            return self.async_create_entry(data=_clean(user_input))
        return self.async_show_form(step_id="init", data_schema=self.add_suggested_values_to_schema(schema(), self.config_entry.options))
