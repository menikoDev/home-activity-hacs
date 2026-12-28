"""Encrypted photos on the disk. Knows nothing about what is in them. Blocking: call it in the executor.

<folder>/<date>/<HHMMSS-xxxx>/event.json and <milliseconds>_<camera>.hap
The list of photos is the list of files, so a power cut loses nothing but the photo being written.
"""
from __future__ import annotations

import json
import logging
import os
import re
import shutil
from dataclasses import dataclass, field
from pathlib import Path

_LOGGER = logging.getLogger(__name__)
EVENT_ID = re.compile(r"\d{4}-\d{2}-\d{2}/\d{6}-[0-9a-f]{4}")
PHOTO = re.compile(r"(\d{13})_([a-z0-9_]+)\.hap")


@dataclass
class Record:
    id: str
    start: float
    end: float | None
    reason: str
    home: bool
    guard: bool
    photos: list[tuple[int, str]] = field(default_factory=list)  # (milliseconds, camera)
    size: int = 0

    def meta(self) -> dict:
        return {"v": 1, "start": self.start, "end": self.end, "reason": self.reason, "home": self.home, "guard": self.guard}

    def as_dict(self) -> dict:
        return {"id": self.id, **{k: v for k, v in self.meta().items() if k != "v"}, "photos": self.photos}


def photo_name(ms: int, camera: str) -> str:
    return f"{ms}_{camera}.hap"


class Store:
    def __init__(self, folder: Path) -> None:
        self.folder = folder

    def _write(self, path: Path, data: bytes) -> None:
        """A half-written file must never look like a whole one."""
        part = path.with_name(path.name + ".part")
        with open(part, "wb") as file:
            file.write(data)
        os.replace(part, path)

    def free_mb(self) -> float:
        self.folder.mkdir(parents=True, exist_ok=True)
        return shutil.disk_usage(self.folder).free / 1e6

    def save_event(self, record: Record) -> None:
        folder = self.folder / record.id
        folder.mkdir(parents=True, exist_ok=True)
        self._write(folder / "event.json", json.dumps(record.meta()).encode())

    def save_photo(self, record_id: str, ms: int, camera: str, data: bytes) -> int:
        self._write(self.folder / record_id / photo_name(ms, camera), data)
        return len(data)

    def path(self, record_id: str, name: str) -> Path | None:
        """Only names this store writes itself. Anything else, such as .., is no photo."""
        if not EVENT_ID.fullmatch(record_id) or not PHOTO.fullmatch(name):
            return None
        path = self.folder / record_id / name
        return path if path.is_file() else None

    def load(self) -> list[Record]:
        """Everything on the disk, oldest first. An event cut off by a restart ends with its last photo."""
        records = []
        for folder in sorted(self.folder.glob("????-??-??/*")):
            name = f"{folder.parent.name}/{folder.name}"
            if not EVENT_ID.fullmatch(name):
                continue
            photos, size = [], 0
            for file in folder.iterdir():
                if file.name.endswith(".part"):
                    file.unlink(missing_ok=True)
                elif match := PHOTO.fullmatch(file.name):
                    photos.append((int(match[1]), match[2]))
                    size += file.stat().st_size
            photos.sort()
            try:
                meta = json.loads((folder / "event.json").read_bytes())
                record = Record(name, float(meta["start"]), meta["end"], str(meta["reason"]), bool(meta["home"]), bool(meta["guard"]), photos, size)
            except (OSError, ValueError, KeyError, TypeError):
                if not photos:
                    _LOGGER.warning("Event %s cannot be read and has no photos", name)
                    continue
                record = Record(name, photos[0][0] / 1000, None, "motion", False, False, photos, size)
            if record.end is None:
                record.end = photos[-1][0] / 1000 if photos else record.start
                self.save_event(record)
            records.append(record)
        return records

    def delete(self, record_id: str) -> None:
        if not EVENT_ID.fullmatch(record_id):
            return
        folder = self.folder / record_id
        shutil.rmtree(folder, ignore_errors=True)
        try:
            folder.parent.rmdir()
        except OSError:
            pass  # other events of this day
