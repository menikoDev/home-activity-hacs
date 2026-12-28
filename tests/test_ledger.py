from activity.ledger import KEEP, STEP, Ledger
from activity.store import Record

T = 1_800_000_000


def test_every_camera_and_recording_by_itself():
    book = Ledger()
    book.made(T, "a", "1800000000000_c1.hap", 100)
    book.made(T + 10, "a", "1800000001000_c1_2000.hav", 5000)
    book.made(T + 20, "b", "1800000002000_c2_2000.hav", 7000)
    book.made(T + 30, "a", "start.hap", 300)
    row, = book.between(T, T + STEP)["rows"]
    assert row["r"] == {"a": {"c1": [100, 5000]}, "b": {"c2": [0, 7000]}}


def test_the_disk_fills_and_empties():
    book = Ledger()
    for at, size in ((0, 500), (10, 900), (20, 200), (STEP, 0)):
        book.disk(T + at, size)
    book.arrived(T + 20, 700)
    book.arrived(T + 30, 200)
    first, second = book.between(T, T + 2 * STEP)["rows"]
    assert (first["d"], first["c"], second["d"]) == ([900, 200], 900, [0, 0])
    # What waited when the time asked for began
    assert book.between(T + STEP, T + 2 * STEP)["before"] == 200 and book.between(T, T + 1)["before"] is None


def test_saved_adopted_and_forgotten():
    book = Ledger()
    book.adopt([Record("old", T, T + 9, "door", False, False, sent=4000), Record("none", T, T, "door", False, False)])
    assert Ledger(book.dump()).between(T, T + 1)["rows"] == [{"t": T, "c": 4000, "d": None, "r": {"old": {"": [4000, 0]}}}]
    book.arrived(T + KEEP * STEP, 1)
    assert len(book.steps) == 1
