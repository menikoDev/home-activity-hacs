"""One photo from a camera: a time limit, one request at a time, no photo twice."""
from __future__ import annotations

import hashlib
import logging

from homeassistant.components.camera import async_get_image
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError

from .const import PHOTO_TIMEOUT

_LOGGER = logging.getLogger(__name__)
# After this many misses in a row a camera is asked less often
PATIENCE = 3
RETRY = 30.0


class Source:
    def __init__(self, hass: HomeAssistant, entity_id: str) -> None:
        self.hass, self.entity_id = hass, entity_id
        self.busy = False
        self.misses = 0
        self._last = b""
        self._asked = float("-inf")

    @property
    def failing(self) -> bool:
        return self.misses >= PATIENCE

    def ready(self, now: float) -> bool:
        return not self.busy and (not self.failing or now - self._asked >= RETRY)

    async def photo(self, now: float) -> bytes | None:
        self.busy, self._asked = True, now
        try:
            image = (await async_get_image(self.hass, self.entity_id, timeout=PHOTO_TIMEOUT)).content
        except (HomeAssistantError, TimeoutError) as err:
            return self._miss(err)
        except Exception as err:  # a camera integration may raise anything, the other cameras go on
            return self._miss(err)
        finally:
            self.busy = False
        mark = hashlib.sha256(image).digest()
        if not image or mark == self._last:
            return self._miss("no new picture")
        self._last, self.misses = mark, 0
        return image

    def _miss(self, err) -> None:
        self.misses += 1
        if self.misses == PATIENCE:
            _LOGGER.warning("%s gives no photos: %s. Trying again every %d seconds", self.entity_id, err, RETRY)
        return None
