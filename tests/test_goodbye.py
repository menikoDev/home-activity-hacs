"""A small camera with RTSP: is it told that nobody looks any more?"""
import asyncio
import base64
import importlib
import shutil
import struct
import sys
import types

import pytest

# The camera part of Home Assistant wants large libraries that are not needed here
sys.modules.setdefault("homeassistant.components.camera", types.ModuleType("camera")).__dict__.setdefault("async_get_stream_source", None)
video = importlib.import_module("activity.video")

FFMPEG = shutil.which("ffmpeg")


async def nals():
    run = await asyncio.create_subprocess_exec(
        FFMPEG, "-loglevel", "quiet", "-f", "lavfi", "-i", "testsrc=s=160x120:r=10:d=60", "-c:v", "libx264", "-preset", "ultrafast", "-tune", "zerolatency", "-g", "10",
        "-x264-params", "slice-max-size=1200", "-pix_fmt", "yuv420p", "-f", "h264", "-", stdout=asyncio.subprocess.PIPE)
    data = (await run.communicate())[0].replace(b"\0\0\0\1", b"\0\0\1")
    return [n for n in data.split(b"\0\0\1") if n]


class Camera:
    def __init__(self, units, silent):
        self.units, self.silent, self.asked, self.over = units, silent, [], asyncio.Event()

    async def __call__(self, reader, writer):
        play = None
        try:
            while True:
                first = await reader.readexactly(1)
                if first == b"$":  # what ffmpeg reports about the picture
                    await reader.readexactly(struct.unpack(">BH", await reader.readexactly(3))[1])
                    continue
                line = (first + await reader.readline()).decode().strip()
                word, seq = line.split()[0], "0"
                while head := (await reader.readline()).decode().strip():
                    if head.lower().startswith("cseq"):
                        seq = head.split(":")[1].strip()
                self.asked.append(word)
                extra, body = "", ""
                if word == "DESCRIBE":
                    sps, pps = (next(base64.b64encode(n).decode() for n in self.units if n[0] & 31 == k) for k in (7, 8))
                    body = f"v=0\r\no=- 0 0 IN IP4 127.0.0.1\r\ns=x\r\nt=0 0\r\nm=video 0 RTP/AVP 96\r\na=rtpmap:96 H264/90000\r\na=fmtp:96 packetization-mode=1;sprop-parameter-sets={sps},{pps}\r\na=control:t0\r\n"
                    extra = f"Content-Type: application/sdp\r\nContent-Length: {len(body)}\r\n"
                elif word == "SETUP":
                    extra = "Transport: RTP/AVP/TCP;unicast;interleaved=0-1\r\nSession: 1\r\n"
                writer.write(f"RTSP/1.0 200 OK\r\nCSeq: {seq}\r\n{extra}\r\n{body}".encode())
                if word == "PLAY":
                    play = asyncio.create_task(self.play(writer))
                if word == "TEARDOWN":
                    break
        except (ConnectionError, asyncio.IncompleteReadError):
            pass
        finally:
            if play:
                play.cancel()
            self.over.set()
            writer.close()

    async def play(self, writer):
        number = frame = 0
        for n in self.units:
            if n[0] & 31 in (1, 5) and n[1] & 128:
                frame += 1
                await asyncio.sleep(.02)
            if self.silent and frame > 40:
                await asyncio.sleep(60)
            packet = struct.pack(">BBHII", 128, 96, number, frame * 9000, 1) + n
            writer.write(b"$\0" + struct.pack(">H", len(packet)) + packet)
            number += 1


@pytest.mark.skipif(not FFMPEG, reason="needs ffmpeg")
@pytest.mark.parametrize("silent", [False, True])
def test_the_camera_is_told(silent, monkeypatch):
    monkeypatch.setattr(video, "GOODBYE", 2)

    async def go():
        camera = Camera(await nals(), silent)
        server = await asyncio.start_server(camera, "127.0.0.1", 0)
        port = server.sockets[0].getsockname()[1]
        run = await asyncio.create_subprocess_exec(
            *video.command(FFMPEG, f"rtsp://127.0.0.1:{port}/x"), stdin=asyncio.subprocess.DEVNULL, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)
        got = 0
        try:
            while True:
                got += len(await asyncio.wait_for(run.stdout.read(65536), 4 if not got else 1))
                if got > 20000 and not silent:
                    break
        except TimeoutError:
            pass
        assert got, "no picture came"
        run.terminate()
        await video.goodbye(run)
        assert run.returncode is not None
        await asyncio.wait_for(camera.over.wait(), 3)
        server.close()
        return camera.asked
    # A camera that has gone silent hears nothing, there the connection only ends
    assert asyncio.run(go())[-1] == ("PLAY" if silent else "TEARDOWN")


def test_one_that_does_not_listen_is_killed(monkeypatch):
    monkeypatch.setattr(video, "GOODBYE", .3)

    async def go():
        run = await asyncio.create_subprocess_exec(
            sys.executable, "-c", "import signal,time;signal.signal(15,signal.SIG_IGN);print(1,flush=True);time.sleep(60)", stdout=asyncio.subprocess.PIPE)
        await run.stdout.readline()
        run.terminate()
        await video.goodbye(run)
        return run.returncode
    assert asyncio.run(go()) == -9
