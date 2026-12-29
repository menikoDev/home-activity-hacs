"""One form for the setup and for later changes."""
from __future__ import annotations

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, OptionsFlow
from homeassistant.core import callback
from homeassistant.helpers import area_registry as ar, device_registry as dr, entity_registry as er, selector as s
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .cloud import Cloud, CloudConflict, CloudDenied, CloudError
from .const import (
    CONF_ASLEEP, CONF_AWAY, CONF_BUCKET, CONF_CLOSED, CONF_DAYS, CONF_DOOR, CONF_ENDPOINT, CONF_ENTRY, CONF_EVERY, CONF_HOME, CONF_KEY, CONF_MOTION, CONF_RECORD, CONF_SECRET, CONF_SIZE,
    CONF_STREAMS, CONF_WATCHED, CONF_ZONES, DEFAULTS, DOMAIN, LISTS,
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
        vol.Required(CONF_EVERY, default=DEFAULTS[CONF_EVERY]): _number(10, 3600, "s"),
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
                return self.async_update_and_abort(entry, data={})
            # The secret is never shown again. An empty field keeps it
            data[CONF_SECRET] = data[CONF_SECRET] or entry.data.get(CONF_SECRET, "")
            if not (error := await self._try(data)):
                return self.async_update_and_abort(entry, data=data)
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


def _floor(hass, entity_id: str) -> str | None:
    entry = er.async_get(hass).async_get(entity_id)
    device = dr.async_get(hass).async_get(entry.device_id) if entry and entry.device_id else None
    area = ar.async_get(hass).async_get_area((entry and entry.area_id) or (device and device.area_id) or "")
    return area.floor_id if area else None


class HomeActivityOptions(OptionsFlow):
    async def async_step_init(self, user_input=None):
        if user_input is not None:
            self._new = _clean(user_input)
            return await self.async_step_zones()
        return self.async_show_form(step_id="init", data_schema=self.add_suggested_values_to_schema(schema(), self.config_entry.options), last_step=False)

    async def async_step_zones(self, user_input=None):
        """Which motion sensors belong to which camera, and where its video comes from."""
        cameras = list(dict.fromkeys(filter(None, [self._new.get(CONF_ENTRY), *self._new[CONF_AWAY]])))
        motion = self._new[CONF_MOTION]
        # A form shows the name of its field. The entity ID is there for two cameras with the same name
        names = {camera: f"{state.name if (state := self.hass.states.get(camera)) else camera} ({camera})" for camera in cameras}
        videos = {camera: f"Video of {name}" for camera, name in names.items()}
        if user_input is not None:
            zones = {camera: list(user_input.get(name) or []) for camera, name in names.items()}
            streams = {camera: user_input.get(name) for camera, name in videos.items()}
            return self.async_create_entry(data={
                **self._new, CONF_ZONES: {camera: sensors for camera, sensors in zones.items() if sensors},
                CONF_STREAMS: {camera: stream for camera, stream in streams.items() if stream and stream != camera},
            })
        field = s.EntitySelector(s.EntitySelectorConfig(include_entities=motion, multiple=True))
        old = self.config_entry.options.get(CONF_ZONES)
        shown = {}
        for camera, name in names.items():
            if old is not None:
                shown[name] = [sensor for sensor in old.get(camera, []) if sensor in motion]
            elif floor := _floor(self.hass, camera):
                # The first time: what is on the same floor
                shown[name] = [sensor for sensor in motion if _floor(self.hass, sensor) == floor]
        streams = self.config_entry.options.get(CONF_STREAMS) or {}
        shown |= {videos[camera]: streams[camera] for camera in cameras if camera in streams}
        form = vol.Schema({
            **({vol.Optional(name): field for name in names.values()} if motion else {}),
            **{vol.Optional(name): _entity("camera") for name in videos.values()},
        })
        return self.async_show_form(step_id="zones", data_schema=self.add_suggested_values_to_schema(form, shown), last_step=True)
