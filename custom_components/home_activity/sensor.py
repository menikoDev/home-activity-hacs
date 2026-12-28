"""Photos today, the space all photos take, and the space that is left on the disk."""
from __future__ import annotations

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import EntityCategory, UnitOfInformation
from homeassistant.util import dt as dt_util

from .entity import ActivityEntity


async def async_setup_entry(hass, entry, async_add_entities) -> None:
    async_add_entities([PhotosToday(entry.runtime_data, "photos_today"), Size(entry.runtime_data, "size"), Free(entry.runtime_data, "free_space")])


class PhotosToday(ActivityEntity, SensorEntity):
    _attr_icon = "mdi:image-multiple"

    @property
    def native_value(self) -> int:
        start = dt_util.start_of_local_day().timestamp() * 1000
        return sum(sum(ms >= start for ms, _camera in r.photos) for r in self.coordinator.index.records if (r.end or 9e12) * 1000 >= start)


class Size(ActivityEntity, SensorEntity):
    _attr_device_class = SensorDeviceClass.DATA_SIZE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_native_unit_of_measurement = UnitOfInformation.MEGABYTES
    _attr_suggested_display_precision = 0

    @property
    def native_value(self) -> float:
        return round(self.coordinator.index.size / 1e6, 1)


class Free(ActivityEntity, SensorEntity):
    """Also useful for a warning long before the photos stop."""

    _attr_device_class = SensorDeviceClass.DATA_SIZE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_native_unit_of_measurement = UnitOfInformation.GIGABYTES
    _attr_suggested_display_precision = 1

    @property
    def native_value(self) -> float | None:
        free = self.coordinator.free_mb
        return None if free is None else round(free / 1000, 1)
