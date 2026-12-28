"""Recording: photos are taken now. Guard active: nobody is home, or the guard is on."""
from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorEntity

from . import rules
from .entity import ActivityEntity


async def async_setup_entry(hass, entry, async_add_entities) -> None:
    async_add_entities([Recording(entry.runtime_data, "recording"), Watching(entry.runtime_data, "watching")])


class Recording(ActivityEntity, BinarySensorEntity):
    _attr_icon = "mdi:camera-burst"

    @property
    def is_on(self) -> bool:
        return self.coordinator.record is not None

    @property
    def extra_state_attributes(self) -> dict:
        """The cameras whose video belongs to a recording now. A stream that is only kept ready is not one of them."""
        return {"video": self.coordinator.writing()}


class Watching(ActivityEntity, BinarySensorEntity):
    _attr_icon = "mdi:shield-check"

    @property
    def is_on(self) -> bool:
        now = self.coordinator.now()
        return now.enabled and rules.armed(now)

    @property
    def extra_state_attributes(self) -> dict:
        """Which cameras can see now, which gave no photo lately, and what happened during the last watch."""
        return {"since": self.coordinator.time(self.coordinator.armed_from), "until": self.coordinator.time(self.coordinator.armed_until), "ready": self.coordinator.ready(), "failing": self.coordinator.failing(), **self.coordinator.absence()}
