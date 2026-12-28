"""Which cameras may take photos now. Pure functions: no Home Assistant, no cameras, no files."""
from __future__ import annotations

from dataclasses import dataclass

DOOR = "door"
MOTION = "motion"
RECORD = "record"

# Somebody is home and the door stays open: photos stop after this time
DOOR_LIMIT = 300.0


@dataclass(frozen=True)
class Now:
    """What the house looks like at one moment."""

    home: bool            # somebody is home. Not known counts as nobody home
    guard: bool = False   # the guard is switched on by hand, also with people at home
    record: bool = False  # "record now" is pressed
    door_open: bool = False
    door_for: float = 0.0  # seconds since the door was opened
    motion: bool = False
    enabled: bool = True


def armed(now: Now) -> bool:
    """Every movement counts: nobody is home, or the guard is on."""
    return now.guard or not now.home


def reason(now: Now) -> str | None:
    """Why photos are taken now. None: no photos."""
    if not now.enabled:
        return None
    if now.record:
        return RECORD
    if now.door_open and (armed(now) or now.door_for < DOOR_LIMIT):
        return DOOR
    if now.motion and armed(now):
        return MOTION
    return None


def allowed(now: Now, entry: bool) -> bool:
    """May this camera look at all? The entry camera always, the others not while people are home."""
    return now.enabled and (entry or armed(now) or now.record)


def wanted(now: Now, entry: bool, near: bool = True) -> bool:
    """near: one of the motion sensors of this camera sees somebody. A door or the button wants every camera."""
    why = reason(now)
    return allowed(now, entry) and why is not None and (why != MOTION or near)


def ready(now: Now, entry: bool) -> bool:
    """Keep the last seconds in memory, so that a video begins before the event. Never while people are at home."""
    return armed(now) and allowed(now, entry)
