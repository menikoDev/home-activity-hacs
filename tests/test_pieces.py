import shutil
import subprocess

import pytest
from activity.pieces import Cutter

FFMPEG = shutil.which("ffmpeg")


def film(seconds, *extra, codec=("-c:v", "libx264", "-preset", "ultrafast")):
    return subprocess.run(
        [FFMPEG, "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc2=s=320x180:r=15", *codec, "-g", "15", "-pix_fmt", "yuv420p", "-t", str(seconds), *extra,
         "-an", "-f", "mp4", "-movflags", "frag_keyframe+empty_moov+default_base_moof", "pipe:1"], capture_output=True, check=True).stdout


def frames(data, tmp_path):
    file = tmp_path / "x.mp4"
    file.write_bytes(data)
    out = subprocess.run([shutil.which("ffprobe"), "-v", "error", "-count_frames", "-show_entries", "stream=nb_read_frames", "-of", "csv=p=0", str(file)], capture_output=True, text=True)
    assert not out.stderr
    return int(out.stdout.strip().strip(","))


@pytest.mark.skipif(not FFMPEG, reason="no ffmpeg here")
def test_every_piece_plays_alone_and_none_is_lost(tmp_path):
    data, cutter, pieces = film(9), Cutter(), []
    for k in range(0, len(data), 1000):  # it comes in any portions
        pieces += cutter.feed(data[k:k + 1000])
    assert [round(p.seconds, 2) for p in pieces] == [2, 2, 2, 2] and [round(p.start, 2) for p in pieces] == [0, 2, 4, 6]
    assert [frames(p.data, tmp_path) for p in pieces] == [30] * 4


@pytest.mark.skipif(not FFMPEG, reason="no ffmpeg here")
def test_h265_gets_the_name_safari_knows(tmp_path):
    try:
        data = film(3, codec=("-c:v", "libx265", "-preset", "ultrafast", "-x265-params", "log-level=none:keyint=15"))
    except subprocess.CalledProcessError:
        pytest.skip("no x265")
    piece, *_ = Cutter().feed(data)
    assert b"hvc1" in piece.data and b"hev1" not in piece.data and frames(piece.data, tmp_path) == round(piece.seconds * 15)


@pytest.mark.parametrize("rubbish", [b"<html>not a video</html>", b"\0\0\0\0ftypisom" * 9])
def test_rubbish_is_refused(rubbish):
    with pytest.raises(ValueError):
        Cutter().feed(rubbish)
