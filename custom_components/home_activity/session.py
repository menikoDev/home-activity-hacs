"""Beginning and end of an event, and when the next photo is due. Pure: the time is passed in."""
from __future__ import annotations

from dataclasses import dataclass, field

FAST_EVERY = 5.0
SLOW_EVERY = 30.0
FAST_FOR = 300.0
# Photos go on for this time after the reason is gone
TAIL = 30.0
# A longer pause makes a new event
GAP = 120.0
MAX_EVENT = 3600.0


@dataclass
class Event:
    start: float
    reason: str
    home: bool
    guard: bool
    last: float
    fast_until: float
    seen: dict[str, float] = field(default_factory=dict)  # camera: last moment it was wanted
    shot: dict[str, float] = field(default_factory=dict)  # camera: start of its last photo
    fast: dict[str, float] = field(default_factory=dict)  # camera: end of its own first minutes

    @property
    def end(self) -> float:
        return self.last + TAIL


class Session:
    def __init__(self) -> None:
        self.event: Event | None = None
        self._door = False

    def tick(self, now: float, why: str | None, cameras: set[str], *, home: bool, guard: bool) -> tuple[Event | None, Event | None]:
        """Tell what is true now. Returns (event that ended, event that began)."""
        ended = began = None
        event = self.event
        if event and (now - event.last > GAP or why and now - event.start >= MAX_EVENT):
            ended, self.event, event = event, None, None
        opened = why == "door" and not self._door
        self._door = why == "door"
        if why:
            if event is None:
                event = began = self.event = Event(now, why, home, guard, now, now + FAST_FOR)
            elif opened or why == "record" and event.reason != "record":
                # A door in the middle of a long event is worth photos every few seconds again
                event.fast_until = now + FAST_FOR
                if event.reason == "motion":
                    event.reason = why
            event.last = now
            for camera in cameras:
                # Somebody reaches this camera late, or comes back to it after a pause: that is worth a video of its own
                if now - event.seen.get(camera, float("-inf")) > GAP:
                    event.fast[camera] = now + FAST_FOR
                event.seen[camera] = now
        return ended, began

    def _fast(self, now: float, camera: str) -> bool:
        return now < max(self.event.fast_until, self.event.fast.get(camera, 0.0))

    def due(self, now: float, allowed: set[str]) -> list[str]:
        """Cameras whose next photo is due. A camera that is not allowed any more gets no tail."""
        event = self.event
        if event is None:
            return []
        return [
            camera for camera, seen in event.seen.items()
            if camera in allowed and now - seen <= TAIL and now - event.shot.get(camera, float("-inf")) >= (FAST_EVERY if self._fast(now, camera) else SLOW_EVERY) - 0.05
        ]

    def filming(self, now: float, allowed: set[str], record: bool) -> set[str]:
        """Cameras whose video belongs to the event. As long as photos come every few seconds, by hand for the whole time."""
        event = self.event
        if event is None:
            return set()
        return {camera for camera, seen in event.seen.items() if camera in allowed and now - seen <= TAIL and (record or self._fast(now, camera))}

    def close(self) -> Event | None:
        event, self.event = self.event, None
        return event
