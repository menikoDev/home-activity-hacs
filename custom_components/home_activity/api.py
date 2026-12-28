"""What the page may ask for. Photos leave Home Assistant only encrypted and only for signed-in users."""
from __future__ import annotations

from aiohttp import web
import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.components.http import HomeAssistantView
from homeassistant.core import HomeAssistant, ServiceCall, SupportsResponse, callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.util import dt as dt_util

from .cloud import CloudError
from .const import DOMAIN


def _coordinator(hass: HomeAssistant):
    entries = hass.config_entries.async_loaded_entries(DOMAIN)
    return entries[0].runtime_data if entries else None


class PhotoView(HomeAssistantView):
    url = "/api/home_activity/photo/{day}/{event}/{name}"
    name = "api:home_activity:photo"
    requires_auth = True

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass

    async def get(self, request: web.Request, day: str, event: str, name: str) -> web.StreamResponse:
        mgr = _coordinator(self.hass)
        try:
            data = await mgr.file(f"{day}/{event}", name) if mgr else None
        except CloudError:
            return web.Response(status=502)
        if data is None:
            return web.Response(status=404)
        return web.Response(body=data, content_type="application/octet-stream", headers={"Cache-Control": "private, max-age=86400"})


@websocket_api.websocket_command({vol.Required("type"): "home_activity/info"})
@callback
def ws_info(hass, connection, msg) -> None:
    if (mgr := _coordinator(hass)) is None:
        return connection.send_error(msg["id"], "not_loaded", "Home Activity is not running")
    connection.send_result(msg["id"], mgr.info())


@websocket_api.websocket_command({
    vol.Required("type"): "home_activity/events", vol.Required("start"): vol.Coerce(float), vol.Required("end"): vol.Coerce(float),
})
@callback
def ws_events(hass, connection, msg) -> None:
    if (mgr := _coordinator(hass)) is None:
        return connection.send_error(msg["id"], "not_loaded", "Home Activity is not running")
    connection.send_result(msg["id"], mgr.index.between(msg["start"], msg["end"], dt_util.utcnow().timestamp()))


@websocket_api.websocket_command({
    vol.Required("type"): "home_activity/usage", vol.Required("start"): vol.Coerce(float), vol.Required("end"): vol.Coerce(float),
})
@callback
def ws_usage(hass, connection, msg) -> None:
    if (mgr := _coordinator(hass)) is None:
        return connection.send_error(msg["id"], "not_loaded", "Home Activity is not running")
    connection.send_result(msg["id"], mgr.ledger.between(msg["start"], msg["end"]))


@websocket_api.websocket_command({
    vol.Required("type"): "home_activity/set_key", vol.Required("public"): str, vol.Optional("replace", default=False): bool,
})
@websocket_api.require_admin
@callback
def ws_set_key(hass, connection, msg) -> None:
    if (mgr := _coordinator(hass)) is None:
        return connection.send_error(msg["id"], "not_loaded", "Home Activity is not running")
    try:
        done = mgr.set_public(msg["public"], msg["replace"])
    except ValueError:
        return connection.send_error(msg["id"], "bad_key", "This is no public key")
    if not done:
        return connection.send_error(msg["id"], "other_key", "There is another key already")
    connection.send_result(msg["id"], mgr.info())


REPORT = vol.Schema({
    vol.Optional("start"): cv.datetime, vol.Optional("end"): cv.datetime,
    vol.Optional("entities", default=[]): cv.entity_ids, vol.Optional("openings", default=[]): cv.entity_ids,
    vol.Optional("connections", default=[]): cv.entity_ids,
})


async def _report(call: ServiceCall) -> dict:
    if (mgr := _coordinator(call.hass)) is None:
        raise ServiceValidationError("Home Activity is not running")
    # Without a time zone it is the time of the home
    start, end = (dt_util.as_utc(call.data[key]) if key in call.data else None for key in ("start", "end"))
    return await mgr.async_report(start, end, call.data["entities"], call.data["openings"], call.data["connections"])


@callback
def async_register(hass: HomeAssistant) -> None:
    hass.services.async_register(DOMAIN, "report", _report, schema=REPORT, supports_response=SupportsResponse.ONLY)
    hass.http.register_view(PhotoView(hass))
    for command in (ws_info, ws_events, ws_usage, ws_set_key):
        websocket_api.async_register_command(hass, command)
