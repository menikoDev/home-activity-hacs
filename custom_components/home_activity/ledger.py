"""What was written, in steps of five minutes: to the cloud, to this disk, and by which recording and camera. Pure: the time is passed in."""
from __future__ import annotations

from collections.abc import Iterable

from .store import PHOTO, VIDEO, Record

STEP = 300
KEEP = 31 * 86400 // STEP


class Ledger:
    def __init__(self, saved: dict | None = None) -> None:
        # step: c bytes that came to the cloud, d [the most, the last] that waited on the disk, r recording: camera: [photos, video]
        self.steps: dict[int, dict] = {int(step): row for step, row in (saved or {}).get("steps", {}).items()}

    def _at(self, now: float) -> dict:
        step = int(now // STEP)
        if step not in self.steps:
            self.steps[step] = {"c": 0, "d": None, "r": {}}
            for old in [s for s in self.steps if s <= step - KEEP]:
                del self.steps[old]
        return self.steps[step]

    def made(self, now: float, record: str, name: str, size: int) -> None:
        """A new photo or piece of video. The small cards of an event belong to no camera and are left out."""
        if match := VIDEO.fullmatch(name) or PHOTO.fullmatch(name):
            sizes = self._at(now)["r"].setdefault(record, {}).setdefault(match[2], [0, 0])
            sizes[1 if VIDEO.fullmatch(name) else 0] += size

    def arrived(self, now: float, size: int) -> None:
        self._at(now)["c"] += size

    def disk(self, now: float, size: int) -> None:
        row = self._at(now)
        row["d"] = [max(size, row["d"][0]) if row["d"] else size, size]

    def adopt(self, records: Iterable[Record]) -> None:
        """Recordings from before the counting: only their whole size is known, not the camera."""
        for record in records:
            if size := record.sent + record.size:
                row = self._at(record.start)
                row["c"] += record.sent
                row["r"][record.id] = {"": [size, 0]}

    def dump(self) -> dict:
        return {"steps": {str(step): row for step, row in self.steps.items()}}

    def between(self, start: float, end: float) -> dict:
        """before: what waited on the disk when this time began. None: not known."""
        rows = sorted(self.steps.items())
        before = [row["d"][1] for step, row in rows if step * STEP < start and row["d"]]
        return {"step": STEP, "before": before[-1] if before else None, "rows": [{"t": step * STEP, **row} for step, row in rows if start <= step * STEP < end]}
