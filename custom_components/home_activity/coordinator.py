"""Connects the parts. The only one that listens to Home Assistant."""
from __future__ import annotations

import re
import asyncio
import base64
import json
import logging
import math
import secrets
from collections.abc import Callable, Coroutine
from datetime import datetime, timedelta
from pathlib import Path

from homeassistant.components.ffmpeg import get_ffmpeg_manager
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EVENT_HOMEASSISTANT_STOP
from homeassistant.core import CALLBACK_TYPE, Event, HomeAssistant, callback
from homeassistant.helpers import area_registry as ar, device_registry as dr, entity_registry as er, issue_registry as ir
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.event import async_track_state_change_event, async_track_time_interval
from homeassistant.helpers.start import async_at_started
from homeassistant.helpers.storage import Store as Settings
from homeassistant.util import dt as dt_util, slugify

from . import report, rules
from .const import (
    CARD_EVERY, CHECK, CHECK_AGAIN, CHECK_CARD_EVERY, CHECK_FIRST, CONF_ASLEEP, CONF_AWAY, CONF_BUCKET, CONF_CLOSED, CONF_DAYS, CONF_DOOR, CONF_ENDPOINT, CONF_ENTRY, CONF_EVERY, CONF_HOME, CONF_KEY,
    CONF_MOTION, CONF_RECORD, CONF_SECRET, CONF_SIZE, CONF_STREAMS, CONF_WATCHED, CONF_ZONES, DEFAULTS, DOMAIN, ENTITIES, EVENT_ENDED, EVENT_STARTED, FOLDER, LENS_WAKE, LISTS,
    MIN_FREE_MB, QUEUE_TIMEOUT, SAME_WATCH, SEND_TIMEOUT, VIDEO_PART,
)
from .cloud import Cloud, CloudConflict, CloudError
from .crypto import encrypt, key_id, read_public
from .index import Index
from .ledger import Ledger
from .session import Session
from .source import Source
from .store import CARDS, Record, Store, photo_name, video_name
from .video import Video

_LOGGER = logging.getLogger(__name__)
SIGNAL = f"{DOMAIN}_update"
# The counting of megabytes is written at most this often, it is not worth more
COUNT_EVERY = 600
MISSING = (None, "unavailable", "unknown")
MOVES = re.compile(r"^button\..*(?:pan|tilt|ptz)_(left|right|up|down)$|^button\..*zoom_(in|out)$|^select\..*_position$")


class Coordinator:
    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass, self.entry = hass, entry
        self.options = {**DEFAULTS, **{key: [] for key in LISTS}, **entry.options}
        media = hass.config.media_dirs.get("local") or hass.config.path("media")
        self.store = Store(Path(media) / FOLDER)
        self.index = Index()
        self.session = Session()
        self.record: Record | None = None
        # The regular photos of one watch and one day, and when each camera took its last one
        self.check: Record | None = None
        self._checked: dict[str, float] = {}
        self.public: bytes | None = None
        self.enabled, self.guard, self.recording_until = True, False, 0.0
        self._settings: Settings[dict] = Settings(hass, 1, DOMAIN)
        self._counts: Settings[dict] = Settings(hass, 1, f"{DOMAIN}_usage")
        self.ledger = Ledger()
        self._counting = False
        self._cameras = list(dict.fromkeys(filter(None, [self.options.get(CONF_ENTRY), *self.options[CONF_AWAY]])))
        self._sources = {camera: Source(hass, camera) for camera in self._cameras}
        try:
            binary = get_ffmpeg_manager(hass).binary
        except ValueError:
            binary = "ffmpeg"
        self._videos = {camera: Video(hass, camera, binary, self._piece, (self.options.get(CONF_STREAMS) or {}).get(camera)) for camera in self._cameras}
        self._zones: dict[str, list[str]] = self.options.get(CONF_ZONES) or {}
        self._every = float(self.options[CONF_EVERY])
        data = entry.data
        self.cloud = Cloud(async_get_clientsession(hass), data[CONF_ENDPOINT], data[CONF_BUCKET], data[CONF_KEY], data[CONF_SECRET]) if data.get(CONF_ENDPOINT) else None
        # Cameras are only a number in the names, because the cloud can read those
        self.numbers: dict[str, str] = {}
        self._wake = asyncio.Event()
        self._skip: set[tuple[str, str]] = set()
        self._saved: dict[str, float] = {}
        self._queue_full = False
        self._ticker: CALLBACK_TYPE | None = None
        self._unsubs: list[Callable[[], None]] = []
        self._door_since: float | None = None
        self._disk_checked = 0.0
        self._disk_full = False
        self.free_mb: float | None = None
        self._ready = False
        self._up: float | None = None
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
        self.numbers = dict(saved.get("cameras", {}))
        # A restart in between does not make two absences out of one
        self.armed_from, self.armed_until = saved.get("armed") or (None, None)
        for camera in self._cameras:
            if camera not in self.numbers:
                self.numbers[camera] = f"c{len(self.numbers) + 1}"
        self._save()
        self.index = Index(await self.hass.async_add_executor_job(self.store.load))
        counts = await self._counts.async_load()
        self.ledger = Ledger(counts)
        if counts is None:
            self.ledger.adopt(self.index.records)
        await self._clean()
        await self._disk()
        self._key_issue()
        self._issue("cloud_denied", False)
        if self.cloud:
            self._task(self._uploader())
        watched = [self.options[CONF_HOME], self.options.get(CONF_DOOR), *self.options[CONF_MOTION], *self.options[CONF_CLOSED], *self._cameras]
        self._unsubs += [
            async_track_state_change_event(self.hass, [entity for entity in watched if entity], self._changed),
            async_track_time_interval(self.hass, self._hourly, timedelta(hours=1)),
            async_track_time_interval(self.hass, self.evaluate, timedelta(seconds=self._every / math.ceil(self._every / 30))),
            self.hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STOP, self._stopping),
            # Before the start is over the phones and sensors are not there yet and it would look like nobody is home
            async_at_started(self.hass, self._started),
        ]

    async def _started(self, _hass: HomeAssistant) -> None:
        self._ready = True
        # Only a real start of Home Assistant, not when the settings were changed
        if DOMAIN + "_up" not in self.hass.data:
            self.hass.data[DOMAIN + "_up"] = dt_util.utcnow().timestamp()
        self._up = self.hass.data[DOMAIN + "_up"]
        self._home_was = self.home
        self.evaluate()

    async def _stopping(self, _event: Event) -> None:
        self._ready = False
        self._stop_ticker()
        self._stop_videos()
        await self._finish(self.session.close(), hurry=True)
        if self.check:
            check, self.check = self.check, None
            await self._end_check(check, hurry=True)

    def _stop_videos(self) -> None:
        for video in self._videos.values():
            video.stop()

    async def async_stop(self) -> None:
        self._ready = False
        while self._unsubs:
            try:
                self._unsubs.pop()()
            except ValueError:
                pass  # the listener for the stop has already run
        self._stop_ticker()
        self._stop_videos()
        await self._finish(self.session.close(), hurry=True)
        if self.check:
            check, self.check = self.check, None
            await self._end_check(check, hurry=True)
        await self._counts.async_save(self._counted())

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
            enabled=self.enabled and self.public is not None and not self._disk_full and not self._queue_full,
        )

    def _lens(self, camera: str) -> str | None:
        """The sensor of a lens cover on the same device."""
        registry = er.async_get(self.hass)
        entry = registry.async_get(camera)
        if entry is None or entry.device_id is None:
            return None
        return next((sensor for sensor in self.options[CONF_CLOSED] if (other := registry.async_get(sensor)) and other.device_id == entry.device_id), None)

    def closed(self, camera: str) -> bool:
        """A closed lens sees nothing. Not known counts as closed."""
        lens = self._lens(camera)
        return lens is not None and self.state(lens) != "off"

    def _switch(self, camera: str, power: dict[str, str]) -> dict | None:
        """What makes a camera see or not: the switch of its power, or the privacy switch on the device of its lens cover."""
        if switch := power.get(camera):
            return {"entity": switch, "on": "on"}
        registry = er.async_get(self.hass)
        lens = registry.async_get(self._lens(camera) or "")
        if lens is None or lens.device_id is None:
            return None
        found = [e.entity_id for e in er.async_entries_for_device(registry, lens.device_id) if e.domain == "switch" and "privacy" in e.entity_id]
        return {"entity": found[0], "on": "off"} if len(found) == 1 else None

    def _moves(self, camera: str) -> dict[str, str]:
        """The buttons that turn and zoom this camera, and the list of its saved positions: everything of the kind on its device."""
        registry = er.async_get(self.hass)
        found: dict[str, str] = {}
        for own in (camera, (self.options.get(CONF_STREAMS) or {}).get(camera)):
            entry = registry.async_get(own or "")
            for other in er.async_entries_for_device(registry, entry.device_id) if entry and entry.device_id else []:
                if match := MOVES.search(other.entity_id):
                    found.setdefault(match[1] or match[2] or "position", other.entity_id)
        return found

    def _waking(self, camera: str, stamp: float) -> bool:
        lens = self.hass.states.get(self._lens(camera) or "")
        return lens is not None and stamp - lens.last_changed.timestamp() < LENS_WAKE

    def ready(self) -> list[str]:
        """Cameras that may look and can see now."""
        now = self.now()
        return [camera for camera in self._cameras if camera in self._cameras_for(now, rules.allowed) and not self._sources[camera].failing]

    def writing(self) -> list[str]:
        return [camera for camera in self._cameras if self._videos[camera].writing]

    def failing(self) -> list[str]:
        return [camera for camera in self._cameras if self._sources[camera].failing]

    def _rooms(self, camera: str) -> list[str]:
        """The rooms whose motion belongs to this camera: those of its sensors, without a list the room it stands in."""
        motion = self.options[CONF_MOTION]
        if known := [self._room(entity) for entity in self._zones.get(camera, []) if entity in motion]:
            return list(dict.fromkeys(known))
        return [room] if (room := self._room(camera)) in {self._room(entity) for entity in motion} else []

    def near(self, camera: str) -> bool:
        """Does one of the motion sensors of this camera see somebody? Without a list of its own: any of them."""
        known = [entity for entity in self._zones.get(camera, []) if entity in self.options[CONF_MOTION]]
        return any(self.state(entity) == "on" for entity in known or self.options[CONF_MOTION])

    def _wanted(self, now: rules.Now) -> set[str]:
        return {camera for camera in self._cameras_for(now, rules.wanted) if rules.wanted(now, camera == self.options.get(CONF_ENTRY), self.near(camera))}

    def _film(self, now: rules.Now, stamp: float) -> None:
        room = not self.cloud or self.index.size <= VIDEO_PART * float(self.options[CONF_SIZE]) * 1e6
        ready = self._cameras_for(now, rules.ready) if room else set()
        film = self.session.filming(stamp, self._cameras_for(now, rules.allowed), now.record) if room and self.record else set()
        for camera, video in self._videos.items():
            video.want(camera in ready, camera in film)

    @callback
    def _piece(self, camera: str, ms: int, length: int, data: bytes) -> None:
        if self.record is not None and self.public is not None:
            self._task(self._keep_piece(self.record, ms, self.numbers[camera], length, data))

    async def _keep_piece(self, record: Record, ms: int, camera: str, length: int, data: bytes) -> None:
        name = video_name(ms, camera, length)
        secret = await self.hass.async_add_executor_job(encrypt, self.public, data, f"{record.id}|{ms}|{camera}|{length}")
        if await self._keep(record, name, secret):
            record.add(name)
        self._tell()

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
            # Off and on again at once is the same watch: the recording that still runs belongs to it
            same = self.armed_until is not None and stamp - self.armed_until < SAME_WATCH
            self.armed_from, self.armed_until = self.armed_from if same else stamp, None
            self._save()
        elif not watching and self.armed_from is not None and self.armed_until is None:
            self.armed_until = stamp
            self._save()
        ended, began = self.session.tick(stamp, why, self._wanted(now) if why else set(), home=now.home, guard=now.guard)
        self._look(stamp, now, watching)
        if ended:
            self._task(self._finish(ended))
        if began:
            self.record = self._new(stamp, began.reason, now)
            self.hass.bus.async_fire(EVENT_STARTED, {"id": self.record.id, "reason": began.reason, "home": now.home, "guard": now.guard})
        self._film(now, stamp)
        for camera in self.session.due(stamp, self._cameras_for(now, rules.allowed)):
            source = self._sources[camera]
            if source.ready(stamp) and self.record is not None and not self._waking(camera, stamp):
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

    def _new(self, stamp: float, reason: str, now: rules.Now) -> Record:
        day = dt_util.as_local(dt_util.utc_from_timestamp(stamp))
        record = Record(f"{day:%Y-%m-%d/%H%M%S}-{secrets.token_hex(2)}", stamp, None, reason, now.home, now.guard)
        self.index.add(record)
        self._task(self._begin(record))
        return record

    def _look(self, stamp: float, now: rules.Now, watching: bool) -> None:
        """The regular photo of every camera, also when nothing moves. They stand together, one list for every day."""
        if self.check and (not watching or not self.check.id.startswith(f"{dt_util.as_local(dt_util.utc_from_timestamp(stamp)):%Y-%m-%d}")):
            self._task(self._end_check(self.check))
            self.check = None
        if not watching:
            self._checked.clear()
            return
        if stamp - self.armed_from < CHECK_FIRST:
            return
        for camera in self._cameras_for(now, rules.allowed):
            source = self._sources[camera]
            # The clock ticks a moment early or late. Without this margin every other photo would be left out
            if stamp - self._checked.get(camera, 0) >= self._every - min(1.0, self._every / 10) and source.ready(stamp) and not self._waking(camera, stamp):
                self._checked[camera] = stamp
                self.check = self.check or self._new(stamp, CHECK, now)
                self._task(self._shoot_check(source, self.check, stamp))

    async def _shoot_check(self, source: Source, record: Record, stamp: float) -> None:
        if not await self._shoot(source, record, stamp) and source.entity_id in self._checked:
            self._checked[source.entity_id] = stamp - max(0.0, self._every - CHECK_AGAIN)

    async def _end_check(self, record: Record, hurry: bool = False) -> None:
        record.end = record.last or record.start
        await self._card(record)
        await self._keep_card(record, "end.hap", hurry)
        self._tell()

    async def _begin(self, record: Record) -> None:
        await self._card(record)
        await self._keep_card(record, "start.hap")

    def _task(self, work: Coroutine) -> None:
        self.entry.async_create_background_task(self.hass, work, DOMAIN)

    def _stop_ticker(self) -> None:
        if self._ticker:
            self._ticker()
            self._ticker = None

    async def _shoot(self, source: Source, record: Record, stamp: float) -> bool:
        photo = await source.photo(stamp)
        # The entry camera needs seconds for a photo. Somebody may have come home since
        if photo is None or self.public is None or source.entity_id not in self._cameras_for(self.now(), rules.allowed):
            return False
        ms, camera = int(dt_util.utcnow().timestamp() * 1000), self.numbers[source.entity_id]
        label = f"{record.id}|{ms}|{camera}"

        data = await self.hass.async_add_executor_job(encrypt, self.public, photo, label)
        if kept := await self._keep(record, photo_name(ms, camera), data):
            record.add(photo_name(ms, camera))
        self._tell()
        return kept

    # --- the cloud, and the disk when there is none or it does not answer

    async def _keep(self, record: Record, name: str, data: bytes, hurry: bool = False) -> bool:
        """Straight to the cloud. To the disk only when that did not work. False: it is lost."""
        if self.cloud and self.cloud.up and not hurry:
            try:
                await self.cloud.put(f"{record.id}/{name}", data, SEND_TIMEOUT)
            except CloudError as err:
                self._cloud_said(err)
            except asyncio.CancelledError:
                # Home Assistant stops now. This write is short and the last chance
                self.store.save(record.id, name, data)
                raise
            else:
                self._cloud_said(None)
                self.ledger.made(dt_util.utcnow().timestamp(), record.id, name, len(data))
                await self._arrived(record, name, len(data))
                return True
        try:
            await self.hass.async_add_executor_job(self.store.save, record.id, name, data)
        except OSError as err:
            _LOGGER.error("A file could not be saved: %s", err)
            return False
        record.waiting[name] = len(data)
        self.ledger.made(dt_util.utcnow().timestamp(), record.id, name, len(data))
        self._count()
        self._wake.set()
        return True

    async def _arrived(self, record: Record, name: str, size: int) -> None:
        record.add(name, cloud=True)
        record.sent += size
        self.ledger.arrived(dt_util.utcnow().timestamp(), size)
        self._count()
        # A running event writes its card now and then, a finished one at once. After a cut the cloud is asked what it has
        pause = CARD_EVERY if record is self.record else CHECK_CARD_EVERY if record is self.check else 0
        if dt_util.utcnow().timestamp() - self._saved.get(record.id, 0) >= pause:
            await self._card(record)

    def _count(self) -> None:
        """What waits on the disk now. It grows without the cloud and shrinks with every file that gets there."""
        self.ledger.disk(dt_util.utcnow().timestamp(), self.index.size)
        if not self._counting:
            self._counting = True
            self._counts.async_delay_save(self._counted, COUNT_EVERY)

    def _counted(self) -> dict:
        self._counting = False
        return self.ledger.dump()

    async def _card(self, record: Record) -> None:
        self._saved = {key: at for key, at in self._saved.items() if key in {r.id for r in (self.record, self.check) if r}} | {record.id: dt_util.utcnow().timestamp()}
        if record in self.index.records:
            await self.hass.async_add_executor_job(self.store.save_event, record)

    async def _keep_card(self, record: Record, name: str, hurry: bool = False) -> None:
        """Why, when and which camera has which number. For looking at the cloud without this Home Assistant."""
        if self.cloud is None or self.public is None:
            return
        card = {**record.meta(), "cameras": {number: self._name(camera) for camera, number in self.numbers.items()}}
        card.pop("cloud", None)
        data = await self.hass.async_add_executor_job(encrypt, self.public, json.dumps(card).encode(), f"{record.id}|{name}")
        await self._keep(record, name, data, hurry)

    def _cloud_said(self, err: CloudError | None) -> None:
        if self.cloud.denied:
            self._issue("cloud_denied", True)
        elif err is None:
            self._issue("cloud_denied", False)

    async def _uploader(self) -> None:
        """Brings what is on the disk to the cloud, the oldest first, one file at a time. New photos do not wait for it."""
        while True:
            try:
                if not await self._upload_one():
                    self._wake.clear()
                    # The pause also finds files nobody woke us for
                    await asyncio.wait_for(self._wake.wait(), 60)
            except TimeoutError:
                pass
            except CloudError as err:
                self._cloud_said(err)
                self._tell()
                await asyncio.sleep(max(1.0, self.cloud.pause))
            except Exception:
                _LOGGER.exception("The queue for the cloud stopped at a file, trying again")
                await asyncio.sleep(60)

    async def _upload_one(self) -> bool:
        if not self.cloud.up:
            await asyncio.sleep(max(0.2, self.cloud.pause))
            return True
        for record in self.index.records:
            if not record.sure and record is not self.record:
                await self._ask_cloud(record)
                return True
        if (found := self.index.oldest(self._skip)) is None:
            return False
        record, name = found
        data = await self.hass.async_add_executor_job(self.store.read, record.id, name)
        if data is not None:
            try:
                await self.cloud.put(f"{record.id}/{name}", data, QUEUE_TIMEOUT)
            except CloudConflict:
                if name not in CARDS:
                    _LOGGER.warning("%s/%s is in the cloud with other content. It stays on the disk", record.id, name)
                    self._skip.add((record.id, name))
                    return True
                # The card was sent just before a restart. The first one is as good
            self._cloud_said(None)
            # First the card, then the file: after a power cut in between it is uploaded once more, never forgotten
            await self._arrived(record, name, len(data))
            if record is self.record:
                await self._card(record)
            await self.hass.async_add_executor_job(self.store.forget, record.id, name)
        record.waiting.pop(name, None)
        self._count()
        if self._queue_full:
            await self._disk()
        self._tell()
        return True

    async def _ask_cloud(self, record: Record) -> None:
        """This event was cut off. The cloud may have photos the card does not know."""
        names = await self.cloud.names(record.id + "/")
        for name in names:
            record.add(name.rsplit("/", 1)[-1], cloud=True)
        record.photos.sort()
        record.video.sort()
        if last := record.last:
            record.end = max(record.end or 0, last)
        record.sure = True
        await self._card(record)
        if not any(name.endswith("/end.hap") for name in names) and "end.hap" not in record.waiting:
            await self._keep_card(record, "end.hap")
        self._tell()

    async def file(self, record_id: str, name: str) -> bytes | None:
        """One encrypted file, wherever it is. CloudError: the cloud does not answer."""
        record = next((r for r in self.index.records if r.id == record_id), None)
        if record is None or not (name in record.waiting or record.in_cloud(name)) or name in CARDS:
            return None
        data = await self.hass.async_add_executor_job(self.store.read, record_id, name)
        if data is None and self.cloud and record.in_cloud(name):
            data = await self.cloud.get(f"{record_id}/{name}")
        return data

    async def _finish(self, event, hurry: bool = False) -> None:
        record = self.record
        if event is None or record is None:
            return
        self.record = None
        record.end, record.reason = min(event.end, dt_util.utcnow().timestamp()), event.reason
        await self._card(record)
        await self._keep_card(record, "end.hap", hurry)
        self.hass.bus.async_fire(EVENT_ENDED, {
            "id": record.id, "reason": record.reason, "home": record.home, "guard": record.guard,
            "photos": len(record.photos), "video": record.seconds(), "seconds": round(record.end - record.start),
        })
        await self._clean()
        self._tell()

    async def _hourly(self, _now: datetime) -> None:
        await self._clean()
        await self._disk()
        self._tell()

    async def _clean(self) -> None:
        for record in self.index.expired(dt_util.utcnow().timestamp(), int(self.options[CONF_DAYS]), float("inf") if self.cloud else float(self.options[CONF_SIZE]), (self.record, self.check)):
            self.index.remove(record)
            await self.hass.async_add_executor_job(self.store.delete, record.id)
        self._count()

    async def _disk(self) -> None:
        self.free_mb = await self.hass.async_add_executor_job(self.store.free_mb)
        full, was = self.free_mb < MIN_FREE_MB, (self._disk_full, self._queue_full)
        if full != self._disk_full:
            self._disk_full = full
            self._issue("disk_full", full)
        # What waits for the cloud is never deleted to make room, because the beginning of an event says the most
        queue = self.cloud is not None and self.index.size > float(self.options[CONF_SIZE]) * 1e6
        if queue != self._queue_full:
            self._queue_full = queue
            self._issue("queue_full", queue)
        if was != (self._disk_full, self._queue_full):
            # Somebody may be moving right now, and no sensor would tell it again
            self.evaluate()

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
        self._settings.async_delay_save(lambda: {"public": public, "enabled": self.enabled, "guard": self.guard, "cameras": self.numbers, "armed": [self.armed_from, self.armed_until]}, 0)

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
            return {"events": 0, "photos": 0, "video": 0}
        end = self.armed_until or float("inf")
        records = [r for r in self.index.records if self.armed_from <= r.start <= end and r.reason != CHECK]
        return {"events": len(records), "photos": sum(len(r.photos) for r in records), "video": sum(r.seconds() for r in records)}

    # --- for a message

    @staticmethod
    def time(stamp: float | None) -> str | None:
        return dt_util.as_local(dt_util.utc_from_timestamp(stamp)).isoformat(timespec="seconds") if stamp else None

    async def async_report(self, start: datetime | None, end: datetime | None, entities: list[str], openings: list[str], connections: list[str]) -> dict:
        """Was everything as it should be? Without times: the last watch, or the last 24 hours when there was none."""
        now = dt_util.utcnow().timestamp()
        until = min(end.timestamp() if end else (self.armed_until or now) if start is None else now, now)
        since = start.timestamp() if start else self.armed_from or now - 86400
        since = min(since, until)
        doors = list(dict.fromkeys(filter(None, [self.options.get(CONF_DOOR), *openings])))
        motions = self.options[CONF_MOTION]
        everything = list(dict.fromkeys([*motions, *doors, *self._cameras, *entities, *connections]))
        history = await self._history(everything, since, until)
        restarts = (self._up,) if self._up and since <= self._up <= until + report.AFTER else ()
        rooms: dict[str, list] = {}
        for entity in motions:
            rooms.setdefault(self._room(entity), []).append(history.get(entity, []))
        seen = report.motion(rooms, since, until)
        lost = []
        for entity in everything:
            a, b, away = since, until, entity in self.options[CONF_AWAY] and entity != self.options.get(CONF_ENTRY)
            if away:
                # These are off while somebody is home, and need some minutes to wake up
                if self.armed_from is None:
                    continue
                a, b = max(since, self.armed_from + report.WAKE), min(until, self.armed_until or until)
                if a >= b:
                    continue
            line = entity in connections
            found = report.gaps(history.get(entity, []), a, b, restarts, (*report.LOST, "off") if line else report.LOST)
            state = self.state(entity)
            fine = not (found and found[-1][1] >= b) if away else state == "on" if line else state not in MISSING
            if found or not fine:
                lost.append({
                    "entity": entity, "name": self._name(entity), "room": self._room(entity), "now": fine, "line": line, "times": len(found),
                    "minutes": round(sum(y - x for x, y in found) / 60), "since": self.time(found[-1][0]) if found else None,
                })
        opened = []
        for entity in doors:
            at = report.times_on(history.get(entity, []), since, until)
            if at or self.state(entity) == "on":
                opened.append({"entity": entity, "name": self._name(entity), "room": self._room(entity), "times": [self.time(x) for x in at], "count": len(at), "open": self.state(entity) == "on"})
        records = [r for r in self.index.records if r.start <= until and (r.end or now) >= since and r.reason != CHECK]
        checks = {camera: sum(1 for r in self.index.records if r.reason == CHECK for ms, number in r.photos if number == self.numbers[camera] and since <= ms / 1000 <= until) for camera in self._cameras}
        # Hints of Home Assistant that somebody chose to ignore are not told
        hints = [issue for issue in ir.async_get(self.hass).issues.values() if issue.active and issue.dismissed_version is None]
        return {
            "start": self.time(since), "end": self.time(until), "minutes": round((until - since) / 60),
            "motion": {"count": sum(item["count"] for item in seen), "rooms": [{**item, "first": self.time(item["first"]), "last": self.time(item["last"])} for item in seen]},
            "openings": opened, "checked": len(everything), "lost": lost,
            "checks": [{"camera": self._camera_name(camera), "photos": count} for camera, count in checks.items()],
            "recordings": len(records), "photos": sum(len(r.photos) for r in records), "video": round(sum(r.seconds() for r in records)),
            "cameras_failing": [self._name(camera) for camera in self.failing()], "enabled": self.enabled and self.public is not None, "disk_full": self._disk_full or self._queue_full,
            # limit_mb: 0 is no limit. Messages written for 0.10 divide by a thousand and would fail without it
            "cloud": {"fine": self.cloud.fine, "waiting": self.index.waiting, "sent_mb": round(self.index.sent / 1e6), "limit_mb": 0} if self.cloud else None,
            "free_gb": round(self.free_mb / 1000, 1) if self.free_mb is not None else None, "restart": self.time(restarts[0]) if restarts else None,
            "hints": [{"domain": issue.domain, "id": issue.issue_id, "new": issue.created.timestamp() >= since, "severity": str(issue.severity) if issue.severity else None} for issue in hints],
        }

    async def _history(self, entities: list[str], since: float, until: float) -> dict[str, report.History]:
        if "recorder" not in self.hass.config.components:
            return {}
        # Only here: without the recorder Home Activity works as well, it just has no numbers from before
        from homeassistant.components.recorder import get_instance, history

        a, b = dt_util.utc_from_timestamp(since), dt_util.utc_from_timestamp(until)
        rows = await get_instance(self.hass).async_add_executor_job(
            lambda: history.get_significant_states(self.hass, a, b, entities, significant_changes_only=False, no_attributes=True)
        )
        return {entity: [(s.last_updated.timestamp(), s.state) for s in states] for entity, states in rows.items()}

    # --- for the page

    def _room(self, entity_id: str) -> str:
        """The area of the entity or its device. Without one, an area whose ID or name begins the entity ID: a renamed area keeps its old ID."""
        areas = ar.async_get(self.hass)
        entry = er.async_get(self.hass).async_get(entity_id)
        area_id = entry.area_id if entry else None
        if area_id is None and entry and entry.device_id:
            device = dr.async_get(self.hass).async_get(entry.device_id)
            area_id = device.area_id if device else None
        if area_id and (area := areas.async_get_area(area_id)):
            return area.name
        name = entity_id.split(".", 1)[1]
        for area in sorted(areas.async_list_areas(), key=lambda item: -len(item.name)):
            if name.startswith((area.id + "_", slugify(area.name) + "_")):
                return area.name
        return self._name(entity_id)

    def _name(self, entity_id: str) -> str:
        state = self.hass.states.get(entity_id)
        return state.name if state else entity_id

    def _camera_name(self, camera: str) -> str:
        return self._room(camera) if camera == self.options.get(CONF_ENTRY) else self._name(camera)

    def info(self) -> dict:
        # A camera on a stream address looks ready even without power. The switch that has its name knows better:
        # "Wyze Camera Power" belongs to "Wyze Camera", and the page draws one line for both
        power = {}
        for switch in self.options[CONF_WATCHED]:
            name = self._name(switch)
            if fits := [c for c in self._cameras if c not in power and (name == self._name(c) or name.startswith(f"{self._name(c)} "))]:
                power[max(fits, key=lambda c: len(self._name(c)))] = switch

        def entities() -> dict:
            """The user or the area may have changed the names, so the page asks which they are."""
            registry = er.async_get(self.hass)
            return {key: found for key, domain in ENTITIES.items() if (found := registry.async_get_entity_id(domain, DOMAIN, f"{DOMAIN}_{key}"))}

        return {
            "key": key_id(self.public).hex() if self.public else None, "entities": entities(),
            "enabled": self.enabled, "guard": self.guard, "recording": self.record.id if self.record else None,
            "disk_full": self._disk_full or self._queue_full, "cloud": {"fine": self.cloud.fine, "waiting": self.index.waiting, "sent": self.index.sent} if self.cloud else None, "days": int(self.options[CONF_DAYS]), "size": self.index.size,
            "first": self.index.records[0].start if self.index.records else None,
            "home": self.options[CONF_HOME], "door": self.options.get(CONF_DOOR),
            "cameras": [
                {"entity": camera, "id": self.numbers[camera], "old": camera.split(".", 1)[1], "name": self._camera_name(camera), "rooms": self._rooms(camera),
                 "closed": self._lens(camera), "power": power.get(camera), "switch": self._switch(camera, power), "moves": self._moves(camera), "live": (self.options.get(CONF_STREAMS) or {}).get(camera) or camera, "failing": self._sources[camera].failing, "video": self._videos[camera].has, "no_video": self._videos[camera].failing} for camera in self._cameras
            ],
            "motion": [{"entity": entity, "room": self._room(entity)} for entity in self.options[CONF_MOTION]],
            "asleep": [{"entity": entity, "room": self._room(entity)} for entity in self.options[CONF_ASLEEP]],
            "watched": [{"entity": entity, "name": self._name(entity)} for entity in self.options[CONF_WATCHED] if entity not in power.values()],
        }
