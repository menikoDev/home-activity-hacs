"""What happened between two times, in numbers. Knows nothing about Home Assistant.

A history is [(time, state)], the oldest first. The first one may be from before the beginning.
"""
from __future__ import annotations

LOST = ("unavailable", "unknown")
# A short silence is normal: a device that joins again, or a slow answer
GAP = 180.0
# So long may a camera that is off at home need until it sees
WAKE = 300.0
# Around a restart everything is silent for a while. That is told once and not for every sensor
BEFORE, AFTER = 180.0, 900.0

type History = list[tuple[float, str]]


def times_on(history: History, start: float, end: float, on: str = "on") -> list[float]:
    """When it began. A sensor that was lost while it was on has not begun again."""
    found, was = [], None
    for at, state in history:
        if state in LOST:
            continue
        if state == on and was is not None and was != on and start <= at <= end:
            found.append(at)
        was = state
    return found


def gaps(history: History, start: float, end: float, restarts: tuple[float, ...] = (), lost: tuple[str, ...] = LOST) -> list[tuple[float, float]]:
    """When it was silent. Not told: short ones, and those that belong to a restart."""
    found: list[tuple[float, float]] = []
    since: float | None = None
    for at, state in [*[item for item in history if item[0] < end], (end, "")]:
        at = min(max(at, start), end)
        if state in lost:
            since = at if since is None else since
        elif since is not None:
            found.append((since, at))
            since = None
    return [
        (a, b) for a, b in found
        if b - a >= GAP and not any(a >= up - BEFORE and b <= up + AFTER for up in restarts)
    ]


def motion(rooms: dict[str, list[History]], start: float, end: float) -> list[dict]:
    """How often each room saw somebody. Two sensors of a room that answer together count once."""
    out = []
    for room, histories in rooms.items():
        # A room is busy while one of its sensors is
        changes = sorted((at, number, state) for number, history in enumerate(histories) for at, state in history if state not in LOST)
        now: dict[int, bool] = {}
        busy, begun = False, []
        for at, number, state in changes:
            known = number in now
            now[number] = state == "on"
            after = any(now.values())
            if after and not busy and known and start <= at <= end:
                begun.append(at)
            busy = after
        if begun:
            out.append({"room": room, "count": len(begun), "first": begun[0], "last": begun[-1]})
    return sorted(out, key=lambda item: -item["count"])
