"""Encrypted photos on the disk. Knows nothing about what is in them. Blocking: call it in the executor.

<folder>/<date>/<HHMMSS-xxxx>/event.json and <milliseconds>_<camera>.hap
Without a cloud the list of photos is the list of files, so a power cut loses nothing but the photo being written.
With a cloud every .hap file here is one that still has to be uploaded, under the same name. What was uploaded stands
in event.json. When the two disagree, the file wins: it is uploaded once more, which changes nothing.
"""
from __future__ import annotations

from bisect import insort
import json
import logging
import os
import re
import shutil
import threading
from dataclasses import dataclass, field
from pathlib import Path

_LOGGER = logging.getLogger(__name__)
EVENT_ID = re.compile(r"\d{4}-\d{2}-\d{2}/\d{6}-[0-9a-f]{4}")
PHOTO = re.compile(r"(\d{13})_([a-z0-9_]+)\.hap")
# Begin and length in milliseconds. A piece of video plays on its own
VIDEO = re.compile(r"(\d{13})_([a-z0-9]+)_(\d{1,6})\.hav")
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
    video: list[tuple[int, str, int]] = field(default_factory=list)  # (milliseconds, camera, length), here or in the cloud
    waiting: dict[str, int] = field(default_factory=dict)  # files on this disk: name, size
    cloud: set[tuple[int, str]] = field(default_factory=set)  # photos the cloud has confirmed
    cloud_video: set[tuple[int, str, int]] = field(default_factory=set)
    sent: int = 0  # bytes in the cloud
    sure: bool = True  # False: cut off, the cloud may have more than this card says

    @property
    def size(self) -> int:
        """Space on this disk."""
        return sum(self.waiting.values())

    @property
    def last(self) -> float | None:
        """The end of the last photo or video, in seconds."""
        ends = [ms for ms, _camera in self.photos] + [ms + length for ms, _camera, length in self.video]
        return max(ends) / 1000 if ends else None

    def add(self, name: str, cloud: bool = False) -> None:
        """A photo or a piece of video, by its name."""
        if match := PHOTO.fullmatch(name):
            what, here, there = (int(match[1]), match[2]), self.photos, self.cloud
        elif match := VIDEO.fullmatch(name):
            what, here, there = (int(match[1]), match[2], int(match[3])), self.video, self.cloud_video
        else:
            return
        if cloud:
            there.add(what)
        if what not in here:
            # Several are encrypted at once, and a later one may be ready first
            insort(here, what)

    def in_cloud(self, name: str) -> bool:
        if match := PHOTO.fullmatch(name):
            return (int(match[1]), match[2]) in self.cloud
        match = VIDEO.fullmatch(name)
        return match is not None and (int(match[1]), match[2], int(match[3])) in self.cloud_video

    def seconds(self) -> int:
        """Video of the camera that has the most of it. Two cameras at the same time are not twice as long."""
        long: dict[str, int] = {}
        for _ms, camera, length in self.video:
            long[camera] = long.get(camera, 0) + length
        return round(max(long.values(), default=0) / 1000)

    def meta(self) -> dict:
        meta = {"v": 1, "start": self.start, "end": self.end, "reason": self.reason, "home": self.home, "guard": self.guard}
        return {**meta, **({"cloud": sorted(self.cloud)} if self.cloud else {}), **({"cloud_video": sorted(self.cloud_video)} if self.cloud_video else {}),
                **({"sent": self.sent} if self.sent else {}), **({} if self.sure else {"sure": False})}

    def as_dict(self) -> dict:
        return {"id": self.id, "start": self.start, "end": self.end, "reason": self.reason, "home": self.home, "guard": self.guard, "photos": sorted(self.photos), "video": sorted(self.video), "bytes": self.sent + self.size}


def photo_name(ms: int, camera: str) -> str:
    return f"{ms}_{camera}.hap"


def video_name(ms: int, camera: str, length: int) -> str:
    return f"{ms}_{camera}_{length}.hav"


class Store:
    def __init__(self, folder: Path) -> None:
        self.folder = folder
        self._cards = threading.Lock()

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
        # Two cameras may finish a photo of one event at the same moment. One after the other, the later knows more
        with self._cards:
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
            here, waiting = [], {}
            for file in folder.iterdir():
                if file.name.endswith(".part"):
                    file.unlink(missing_ok=True)
                elif PHOTO.fullmatch(file.name) or VIDEO.fullmatch(file.name):
                    here.append(file.name)
                    waiting[file.name] = file.stat().st_size
                elif file.name in CARDS:
                    waiting[file.name] = file.stat().st_size
            try:
                meta = json.loads((folder / "event.json").read_bytes())
                record = Record(name, float(meta["start"]), meta["end"], str(meta["reason"]), bool(meta["home"]), bool(meta["guard"]), waiting=waiting,
                                cloud={(int(ms), str(camera)) for ms, camera in meta.get("cloud", [])},
                                cloud_video={(int(ms), str(camera), int(length)) for ms, camera, length in meta.get("cloud_video", [])},
                                sent=int(meta.get("sent", 0)), sure=bool(meta.get("sure", True)))
            except (OSError, ValueError, KeyError, TypeError):
                if not here:
                    _LOGGER.warning("Event %s cannot be read and has no photos", name)
                    continue
                record = Record(name, min(int(file[:13]) for file in here) / 1000, None, "motion", False, False, waiting=waiting, sure=False)
            record.photos, record.video = sorted(record.cloud), sorted(record.cloud_video)
            for file in here:
                record.add(file)
            record.photos.sort()
            record.video.sort()
            if record.end is None:
                record.end, record.sure = record.last or record.start, False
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
