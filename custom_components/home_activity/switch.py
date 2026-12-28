"""Photos: the main switch. Guard: every movement counts, also with people at home. Record: all cameras now."""
from __future__ import annotations

from homeassistant.components.switch import SwitchEntity

from .entity import ActivityEntity

SWITCHES = {
    "photos": ("mdi:camera", lambda c: c.enabled, lambda c, on: c.set_enabled(on)),
    "guard": ("mdi:shield-home", lambda c: c.guard, lambda c, on: c.set_guard(on)),
    "record": ("mdi:record-rec", lambda c: c.record_now, lambda c, on: c.set_record(on)),
}


async def async_setup_entry(hass, entry, async_add_entities) -> None:
    async_add_entities(ActivitySwitch(entry.runtime_data, key) for key in SWITCHES)


class ActivitySwitch(ActivityEntity, SwitchEntity):
    def __init__(self, coordinator, key: str) -> None:
        super().__init__(coordinator, key)
        self._attr_icon, self._is_on, self._set = SWITCHES[key]

    @property
    def is_on(self) -> bool:
        return self._is_on(self.coordinator)

    async def async_turn_on(self, **kwargs) -> None:
        self._set(self.coordinator, True)

    async def async_turn_off(self, **kwargs) -> None:
        self._set(self.coordinator, False)
