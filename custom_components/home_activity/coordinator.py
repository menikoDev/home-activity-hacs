"""Connects the parts. The only one that listens to Home Assistant."""
from __future__ import annotations

import base64
import logging
import secrets
from collections.abc import Callable, Coroutine
from datetime import datetime, timedelta
from pathlib import Path

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EVENT_HOMEASSISTANT_STOP
from homeassistant.core import CALLBACK_TYPE, Event, HomeAssistant, callback
from homeassistant.helpers import area_registry as ar, device_registry as dr, entity_registry as er, issue_registry as ir
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.event import async_track_state_change_event, async_track_time_interval
from homeassistant.helpers.start import async_at_started
from homeassistant.helpers.storage import Store as Settings
from homeassistant.util import dt as dt_util

from . import rules
from .const import (
    CONF_ASLEEP, CONF_AWAY, CONF_CLOSED, CONF_DAYS, CONF_DOOR, CONF_ENTRY, CONF_HOME, CONF_MOTION, CONF_RECORD, CONF_SIZE,
    CONF_WATCHED, DEFAULTS, DOMAIN, EVENT_ENDED, EVENT_STARTED, FOLDER, LISTS, MIN_FREE_MB,
)
from .crypto import encrypt, key_id, read_public
from .index import Index
from .session import Session
from .source import Source
from .store import Record, Store

_LOGGER = logging.getLogger(__name__)
SIGNAL = f"{DOMAIN}_update"
MISSING = (None, "unavailable", "unknown")


class Coordinator:
    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass, self.entry = hass, entry
        self.options = {**DEFAULTS, **{key: [] for key in LISTS}, **entry.data, **entry.options}
        media = hass.config.media_dirs.get("local") or hass.config.path("media")
        self.store = Store(Path(media) / FOLDER)
        self.index = Index()
        self.session = Session()
        self.record: Record | None = None
        self.public: bytes | None = None
        self.enabled, self.guard, self.recording_until = True, False, 0.0
        self._settings: Settings[dict] = Settings(hass, 1, DOMAIN)
        self._cameras = list(dict.fromkeys(filter(None, [self.options.get(CONF_ENTRY), *self.options[CONF_AWAY]])))
        self._sources = {camera: Source(hass, camera) for camera in self._cameras}
        self._ticker: CALLBACK_TYPE | None = None
        self._unsubs: list[Callable[[], None]] = []
        self._door_since: float | None = None
        self._disk_checked = 0.0
        self._disk_full = False
        self.free_mb: float | None = None
        self._ready = False
        self._home_was: bool | None = None
        # The last time every movement counted: from, and until (None: still)
        self.armed_from: float | None = None
        self.armed_until: float | None = None

    # --- start and stop

    async def async_start(self) -> None:
        saved = await self._settings.async_load() or {}
        self.enabled, self.guard = saved.get("enabled", True), saved.get("guard", False)
        if saved.get("public"):
            self.public = read_public(saved["public"])
        self.index = Index(await self.hass.async_add_executor_job(self.store.load))
        await self._clean()
        await self._disk()
        self._key_issue()
        watched = [self.options[CONF_HOME], self.options.get(CONF_DOOR), *self.options[CONF_MOTION], *self.options[CONF_CLOSED]]
        self._unsubs += [
            async_track_state_change_event(self.hass, [entity for entity in watched if entity], self._changed),
            async_track_time_interval(self.hass, self._hourly, timedelta(hours=1)),
            self.hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STOP, self._stopping),
            # Before the start is over the phones and sensors are not there yet and it would look like nobody is home
            async_at_started(self.hass, self._started),
        ]

    async def _started(self, _hass: HomeAssistant) -> None:
        self._ready = True
        self._home_was = self.home
        self.evaluate()

    async def _stopping(self, _event: Event) -> None:
        self._ready = False
        self._stop_ticker()
        await self._finish(self.session.close())

    async def async_stop(self) -> None:
        self._ready = False
        while self._unsubs:
            try:
                self._unsubs.pop()()
            except ValueError:
                pass  # the listener for the stop has already run
        self._stop_ticker()
        await self._finish(self.session.close())

    # --- what is true now

    def state(self, entity_id: str | None) -> str | None:
        state = self.hass.states.get(entity_id) if entity_id else None
        return state.state if state else None

    @property
    def home(self) -> bool:
        """Only "on" is somebody home. Not known counts as nobody home."""
        return self.state(self.options[CONF_HOME]) == "on"

    @property
    def record_now(self) -> bool:
        return dt_util.utcnow().timestamp() < self.recording_until

    def now(self) -> rules.Now:
        now = dt_util.utcnow().timestamp()
        door = self.hass.states.get(self.options.get(CONF_DOOR) or "")
        is_open = door is not None and door.state == "on"
        if not is_open:
            self._door_since = None
        elif self._door_since is None:
            self._door_since = min(now, door.last_changed.timestamp())
        return rules.Now(
            home=self.home, guard=self.guard, record=self.record_now, door_open=is_open,
            door_for=now - self._door_since if self._door_since else 0.0,
            motion=any(self.state(entity) == "on" for entity in self.options[CONF_MOTION]),
            enabled=self.enabled and self.public is not None and not self._disk_full,
        )

    def closed(self, camera: str) -> bool:
        """A lens cover on the same device says the camera sees nothing. Not known counts as closed."""
        registry = er.async_get(self.hass)
        entry = registry.async_get(camera)
        if entry is None or entry.device_id is None:
            return False
        for sensor in self.options[CONF_CLOSED]:
            other = registry.async_get(sensor)
            if other is not None and other.device_id == entry.device_id and self.state(sensor) != "off":
                return True
        return False

    def ready(self) -> list[str]:
        """Cameras that may look and can see now."""
        now = self.now()
        return [camera for camera in self._cameras if camera in self._cameras_for(now, rules.allowed) and not self._sources[camera].failing]

    def failing(self) -> list[str]:
        return [camera for camera in self._cameras if self._sources[camera].failing]

    def _cameras_for(self, now: rules.Now, test: Callable[[rules.Now, bool], bool]) -> set[str]:
        return {
            camera for camera in self._cameras
            if test(now, camera == self.options.get(CONF_ENTRY)) and self.state(camera) not in MISSING and not self.closed(camera)
        }

    # --- the work

    @callback
    def _changed(self, event: Event) -> None:
        if event.data["entity_id"] == self.options[CONF_HOME] and self._ready:
            home, was, self._home_was = self.home, self._home_was, self.home
            if home and was is False and self.guard:
                # Somebody came back: the guard that was switched on by hand is over
                self.guard = False
                self._save()
        self.evaluate()

    @callback
    def evaluate(self, _now: datetime | None = None) -> None:
        if not self._ready:
            return
        stamp, now = dt_util.utcnow().timestamp(), self.now()
        why = rules.reason(now)
        watching = now.enabled and rules.armed(now)
        if watching and (self.armed_from is None or self.armed_until is not None):
            self.armed_from, self.armed_until = stamp, None
        elif not watching and self.armed_from is not None and self.armed_until is None:
            self.armed_until = stamp
        ended, began = self.session.tick(stamp, why, self._cameras_for(now, rules.wanted) if why else set(), home=now.home, guard=now.guard)
        if ended:
            self._task(self._finish(ended))
        if began:
            day = dt_util.as_local(dt_util.utc_from_timestamp(stamp))
            self.record = Record(f"{day:%Y-%m-%d/%H%M%S}-{secrets.token_hex(2)}", stamp, None, began.reason, now.home, now.guard)
            self.index.add(self.record)
            self._task(self._begin(self.record))
            self.hass.bus.async_fire(EVENT_STARTED, {"id": self.record.id, "reason": began.reason, "home": now.home, "guard": now.guard})
        for camera in self.session.due(stamp, self._cameras_for(now, rules.allowed)):
            source = self._sources[camera]
            if source.ready(stamp) and self.record is not None:
                self.session.event.shot[camera] = stamp
                self._task(self._shoot(source, self.record, stamp))
        if self.session.event or self.record_now:
            if self._ticker is None:
                self._ticker = async_track_time_interval(self.hass, self.evaluate, timedelta(seconds=1))
            if stamp - self._disk_checked > 60:
                self._disk_checked = stamp
                self._task(self._disk())
        else:
            self._stop_ticker()
        self._tell()

    async def _begin(self, record: Record) -> None:
        await self.hass.async_add_executor_job(self.store.save_event, record)

    def _task(self, work: Coroutine) -> None:
        self.entry.async_create_background_task(self.hass, work, DOMAIN)

    def _stop_ticker(self) -> None:
        if self._ticker:
            self._ticker()
            self._ticker = None

    async def _shoot(self, source: Source, record: Record, stamp: float) -> None:
        photo = await source.photo(stamp)
        # The entry camera needs seconds for a photo. Somebody may have come home since
        if photo is None or self.public is None or source.entity_id not in self._cameras_for(self.now(), rules.allowed):
            return
        ms, camera = int(dt_util.utcnow().timestamp() * 1000), source.entity_id.split(".", 1)[1]
        label = f"{record.id}|{ms}|{camera}"

        def work() -> int:
            return self.store.save_photo(record.id, ms, camera, encrypt(self.public, photo, label))

        try:
            size = await self.hass.async_add_executor_job(work)
        except OSError as err:
            _LOGGER.error("A photo could not be saved: %s", err)
            return
        record.photos.append((ms, camera))
        record.size += size
        self._tell()

    async def _finish(self, event) -> None:
        record = self.record
        if event is None or record is None:
            return
        self.record = None
        record.end, record.reason = min(event.end, dt_util.utcnow().timestamp()), event.reason
        await self.hass.async_add_executor_job(self.store.save_event, record)
        self.hass.bus.async_fire(EVENT_ENDED, {
            "id": record.id, "reason": record.reason, "home": record.home, "guard": record.guard,
            "photos": len(record.photos), "seconds": round(record.end - record.start),
        })
        await self._clean()
        self._tell()

    async def _hourly(self, _now: datetime) -> None:
        await self._clean()
        await self._disk()
        self._tell()

    async def _clean(self) -> None:
        for record in self.index.expired(dt_util.utcnow().timestamp(), int(self.options[CONF_DAYS]), int(self.options[CONF_SIZE]), self.record):
            self.index.remove(record)
            await self.hass.async_add_executor_job(self.store.delete, record.id)

    async def _disk(self) -> None:
        self.free_mb = await self.hass.async_add_executor_job(self.store.free_mb)
        full = self.free_mb < MIN_FREE_MB
        if full != self._disk_full:
            self._disk_full = full
            self._issue("disk_full", full)

    # --- settings

    def _issue(self, name: str, there: bool) -> None:
        if there:
            ir.async_create_issue(self.hass, DOMAIN, name, is_fixable=False, severity=ir.IssueSeverity.WARNING, translation_key=name)
        else:
            ir.async_delete_issue(self.hass, DOMAIN, name)

    def _key_issue(self) -> None:
        self._issue("no_key", self.public is None)

    def _save(self) -> None:
        public = base64.b64encode(self.public).decode() if self.public else None
        self._settings.async_delay_save(lambda: {"public": public, "enabled": self.enabled, "guard": self.guard}, 0)

    def _tell(self) -> None:
        async_dispatcher_send(self.hass, SIGNAL)

    def set_enabled(self, on: bool) -> None:
        self.enabled = on
        self._save()
        self.evaluate()

    def set_guard(self, on: bool) -> None:
        self.guard = on
        self._save()
        self.evaluate()

    def set_record(self, on: bool) -> None:
        self.recording_until = dt_util.utcnow().timestamp() + float(self.options[CONF_RECORD]) * 60 if on else 0.0
        self.evaluate()

    def set_public(self, text: str, replace: bool) -> bool:
        """False: there is another key already. Old photos keep needing the old key."""
        public = read_public(text)
        if self.public is not None and self.public != public and not replace:
            return False
        if self.public is not None and self.public != public:
            _LOGGER.warning("The key of Home Activity was replaced. Photos taken before need the old key")
        self.public = public
        self._save()
        self._key_issue()
        self.evaluate()
        return True

    def absence(self) -> dict:
        """What happened during the last time of watching."""
        if self.armed_from is None:
            return {"events": 0, "photos": 0}
        end = self.armed_until or float("inf")
        records = [r for r in self.index.records if self.armed_from <= r.start <= end]
        return {"events": len(records), "photos": sum(len(r.photos) for r in records)}

    # --- for the page

    def _room(self, entity_id: str) -> str:
        """The area of the entity or its device. Without one, an area whose name begins the entity ID."""
        areas = ar.async_get(self.hass)
        entry = er.async_get(self.hass).async_get(entity_id)
        area_id = entry.area_id if entry else None
        if area_id is None and entry and entry.device_id:
            device = dr.async_get(self.hass).async_get(entry.device_id)
            area_id = device.area_id if device else None
        if area_id and (area := areas.async_get_area(area_id)):
            return area.name
        name = entity_id.split(".", 1)[1]
        for area in sorted(areas.async_list_areas(), key=lambda item: -len(item.id)):
            if name.startswith(area.id + "_"):
                return area.name
        return self._name(entity_id)

    def _name(self, entity_id: str) -> str:
        state = self.hass.states.get(entity_id)
        return state.name if state else entity_id

    def info(self) -> dict:
        def closed_by(camera: str) -> str | None:
            registry = er.async_get(self.hass)
            entry = registry.async_get(camera)
            return next((s for s in self.options[CONF_CLOSED] if entry and entry.device_id and (o := registry.async_get(s)) and o.device_id == entry.device_id), None)

        return {
            "key": key_id(self.public).hex() if self.public else None,
            "enabled": self.enabled, "guard": self.guard, "recording": self.record.id if self.record else None,
            "disk_full": self._disk_full, "days": int(self.options[CONF_DAYS]), "size": self.index.size,
            "first": self.index.records[0].start if self.index.records else None,
            "home": self.options[CONF_HOME], "door": self.options.get(CONF_DOOR),
            "cameras": [
                {"entity": camera, "id": camera.split(".", 1)[1], "name": self._room(camera) if camera == self.options.get(CONF_ENTRY) else self._name(camera),
                 "closed": closed_by(camera), "failing": self._sources[camera].failing} for camera in self._cameras
            ],
            "motion": [{"entity": entity, "room": self._room(entity)} for entity in self.options[CONF_MOTION]],
            "asleep": [{"entity": entity, "room": self._room(entity)} for entity in self.options[CONF_ASLEEP]],
            "watched": [{"entity": entity, "name": self._name(entity)} for entity in self.options[CONF_WATCHED]],
        }
