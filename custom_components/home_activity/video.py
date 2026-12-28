"""Video from one camera: ffmpeg copies the stream into memory, nothing readable reaches the disk.

While everything is watched the stream runs all the time and the last seconds stay in memory, so a video begins
before the door opens. Those seconds are thrown away when nothing happens.
"""
from __future__ import annotations

import asyncio
import logging
from collections import deque
from collections.abc import Callable

from homeassistant.components.camera import async_get_stream_source
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.util import dt as dt_util

from .pieces import Cutter, Piece

_LOGGER = logging.getLogger(__name__)
# Seconds before the event that are kept
BEFORE = 8.0
# A camera whose last piece is older does not count as filming
FRESH = 15.0
# A stream that is silent for so long is started again
SILENT = 20.0
# Seconds that ffmpeg gets to say goodbye to the camera
GOODBYE = 5.0
FIRST_PAUSE, LONGEST_PAUSE = 2.0, 60.0
PATIENCE = 3
# The first pieces come faster than real time. The second one tells better when they were filmed
SETTLE = 2
# The clock of the camera may run differently from ours, and a camera may jump
EARLY, LATE = 1.5, 15.0


def command(binary: str, source: str) -> list[str]:
    # Only the picture, never the sound
    tcp = ["-rtsp_transport", "tcp"] if source.startswith(("rtsp://", "rtsps://")) else []
    # No -nostdin: with it ffmpeg does not notice that it is asked to end. Its input is empty anyway
    return [binary, "-hide_banner", "-loglevel", "quiet", *tcp, "-i", source, "-map", "0:v:0", "-c", "copy", "-an",
            "-f", "mp4", "-movflags", "frag_keyframe+empty_moov+default_base_moof", "pipe:1"]



async def goodbye(run: asyncio.subprocess.Process) -> None:
    """Asked to end, ffmpeg tells the camera that nobody looks any more. Killed at once it does not, and a camera may keep its light on. One that does not listen is killed."""
    try:
        # What it still writes is thrown away, a full pipe would hold it up
        await asyncio.wait_for(run.communicate(), GOODBYE)
    except TimeoutError:
        run.kill()
        await run.wait()


class Video:
    def __init__(self, hass: HomeAssistant, entity_id: str, binary: str, piece: Callable[[str, int, int, bytes], None], stream: str | None = None) -> None:
        self.hass, self.entity_id, self._binary, self._piece = hass, entity_id, binary, piece
        # The entity that has the stream. Photos and the lens stay with the camera itself
        self._from = stream or entity_id
        self._task: asyncio.Task | None = None
        self._before: deque[tuple[int, int, bytes]] = deque()
        self._last = 0
        self.filming = False
        self.fails = 0
        # None: not asked yet. False: this camera has no stream, only photos
        self.has: bool | None = None

    @property
    def running(self) -> bool:
        return self._task is not None and not self._task.done()

    @property
    def failing(self) -> bool:
        return self.fails >= PATIENCE

    @property
    def writing(self) -> bool:
        """Video of an event really arrives now, not only: it should."""
        return self.filming and self.running and dt_util.utcnow().timestamp() * 1000 - self._last < FRESH * 1000

    def want(self, run: bool, film: bool) -> None:
        """run: keep the stream open. film: this belongs to an event."""
        if film and not self.filming:
            waiting, self._before = list(self._before), deque()
            self.filming = True
            for piece in waiting:
                self._piece(self.entity_id, *piece)
        self.filming = film
        if (run or film) and not self.running and self.has is not False:
            self._task = self.hass.async_create_background_task(self._work(), f"home_activity video {self.entity_id}")
        elif not (run or film) and self._task is not None:
            self.stop()

    def stop(self) -> None:
        self.filming = False
        self._before.clear()
        if self._task:
            self._task.cancel()
            self._task = None

    async def _work(self) -> None:
        while True:
            try:
                source = await async_get_stream_source(self.hass, self._from)
            except (HomeAssistantError, TimeoutError):
                source = ""
            except Exception:  # a camera integration may raise anything
                source = ""
            if source is None:
                self.has = False
                _LOGGER.info("%s has no stream that can be recorded, it gives photos only", self.entity_id)
                return
            good = bool(source) and await self._stream(source)
            self.fails = 0 if good else self.fails + 1
            if self.fails == PATIENCE:
                # Without the reason of ffmpeg: it would have the address and the password of the camera in it
                _LOGGER.warning("%s gives no video. Trying again, photos go on", self.entity_id)
            await asyncio.sleep(min(LONGEST_PAUSE, FIRST_PAUSE * 2 ** min(self.fails, 6)))

    async def _stream(self, source: str) -> bool:
        """Until the stream ends. True: it gave video."""
        try:
            run = await asyncio.create_subprocess_exec(
                *command(self._binary, source), stdin=asyncio.subprocess.DEVNULL, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)
        except OSError:
            _LOGGER.error("ffmpeg cannot be started, there will be no video")
            return False
        cutter, zero, good, first = Cutter(), None, False, []
        try:
            while data := await asyncio.wait_for(run.stdout.read(262144), SILENT):
                for piece in cutter.feed(data):
                    # A piece cannot arrive before its end was filmed, so the smallest difference is the best
                    guess = dt_util.utcnow().timestamp() - piece.start - piece.seconds
                    self.has, good, self.fails = True, True, 0
                    if first is not None:
                        first.append(piece)
                        zero = min(zero or guess, guess)
                        if len(first) >= SETTLE:
                            self._all(first, zero)
                            first = None
                        continue
                    if guess < zero - EARLY or guess > zero + LATE:
                        zero = guess
                    self._all([piece], zero)
        except (TimeoutError, ValueError):
            pass
        finally:
            # Not waiting here for ever, also when the task is cancelled
            if run.returncode is None:
                run.terminate()
            self.hass.async_create_background_task(goodbye(run), "home_activity ffmpeg ends")
        if first:
            self._all(first, zero)
        return good

    def _all(self, pieces: list[Piece], zero: float) -> None:
        for piece in pieces:
            self._got(round((zero + piece.start) * 1000), round(piece.seconds * 1000), piece.data)

    def _got(self, ms: int, length: int, data: bytes) -> None:
        # One after the other, also when the clock was put right
        ms = max(ms, self._last)
        self._last = ms + length
        if self.filming:
            self._piece(self.entity_id, ms, length, data)
            return
        self._before.append((ms, length, data))
        while len(self._before) > 1 and ms + length - self._before[1][0] >= BEFORE * 1000:
            self._before.popleft()
