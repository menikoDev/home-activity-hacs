"""Encrypted photos on the disk. Knows nothing about what is in them. Blocking: call it in the executor.

<folder>/<date>/<HHMMSS-xxxx>/event.json and <milliseconds>_<camera>.hap
Without a cloud the list of photos is the list of files, so a power cut loses nothing but the photo being written.
With a cloud every .hap file here is one that still has to be uploaded, under the same name. What was uploaded stands
in event.json. When the two disagree, the file wins: it is uploaded once more, which changes nothing.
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
# What the cloud needs to know about an event: encrypted, at its start and at its end
CARDS = ("start.hap", "end.hap")


@dataclass
class Record:
    id: str
    start: float
    end: float | None
    reason: str
    home: bool
    guard: bool
    photos: list[tuple[int, str]] = field(default_factory=list)  # (milliseconds, camera), here or in the cloud
    waiting: dict[str, int] = field(default_factory=dict)  # files on this disk: name, size
    cloud: set[tuple[int, str]] = field(default_factory=set)  # photos the cloud has confirmed
    sure: bool = True  # False: cut off, the cloud may have more than this card says

    @property
    def size(self) -> int:
        """Space on this disk."""
        return sum(self.waiting.values())

    def meta(self) -> dict:
        meta = {"v": 1, "start": self.start, "end": self.end, "reason": self.reason, "home": self.home, "guard": self.guard}
        return {**meta, **({"cloud": sorted(self.cloud)} if self.cloud else {}), **({} if self.sure else {"sure": False})}

    def as_dict(self) -> dict:
        return {"id": self.id, "start": self.start, "end": self.end, "reason": self.reason, "home": self.home, "guard": self.guard, "photos": sorted(self.photos)}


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

    def save(self, record_id: str, name: str, data: bytes) -> None:
        folder = self.folder / record_id
        folder.mkdir(parents=True, exist_ok=True)
        self._write(folder / name, data)

    def read(self, record_id: str, name: str) -> bytes | None:
        try:
            return (self.folder / record_id / name).read_bytes()
        except FileNotFoundError:
            return None

    def forget(self, record_id: str, name: str) -> None:
        """Only after the cloud has confirmed it."""
        (self.folder / record_id / name).unlink(missing_ok=True)

    def load(self) -> list[Record]:
        """Everything on the disk, oldest first. An event cut off by a restart ends with its last photo."""
        records = []
        for folder in sorted(self.folder.glob("????-??-??/*")):
            name = f"{folder.parent.name}/{folder.name}"
            if not EVENT_ID.fullmatch(name):
                continue
            photos, waiting = set(), {}
            for file in folder.iterdir():
                if file.name.endswith(".part"):
                    file.unlink(missing_ok=True)
                elif match := PHOTO.fullmatch(file.name):
                    photos.add((int(match[1]), match[2]))
                    waiting[file.name] = file.stat().st_size
                elif file.name in CARDS:
                    waiting[file.name] = file.stat().st_size
            try:
                meta = json.loads((folder / "event.json").read_bytes())
                record = Record(name, float(meta["start"]), meta["end"], str(meta["reason"]), bool(meta["home"]), bool(meta["guard"]), [], waiting,
                                {(int(ms), str(camera)) for ms, camera in meta.get("cloud", [])}, bool(meta.get("sure", True)))
            except (OSError, ValueError, KeyError, TypeError):
                if not photos:
                    _LOGGER.warning("Event %s cannot be read and has no photos", name)
                    continue
                record = Record(name, min(photos)[0] / 1000, None, "motion", False, False, [], waiting, sure=False)
            record.photos = sorted(photos | record.cloud)
            if record.end is None:
                record.end, record.sure = record.photos[-1][0] / 1000 if record.photos else record.start, False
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
