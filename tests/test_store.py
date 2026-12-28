import json
from activity.index import Index
from activity.store import Record, Store, photo_name

ID = "2026-12-28/101112-ab12"
MS = 1798449072000


def event(store, id_=ID, start=1798449072.0, end=1798449100.0, photos=1):
    r = Record(id_, start, end, "door", False, False)
    store.save_event(r)
    for n in range(photos):
        r.size += store.save_photo(id_, MS + n, "entry", b"x" * 100)
        r.photos.append((MS + n, "entry"))
    return r


def test_what_was_saved_is_there_after_a_restart(tmp_path):
    store = Store(tmp_path / "a")
    saved = event(store, photos=3)
    assert Store(tmp_path / "a").load() == [saved]


def test_event_cut_off_by_a_restart_ends_with_its_last_photo(tmp_path):
    store = Store(tmp_path)
    event(store, end=None, photos=2)
    (tmp_path / ID / "123.hap.part").write_bytes(b"half")
    record, = store.load()
    assert record.end == (MS + 1) / 1000 and not list((tmp_path / ID).glob("*.part"))
    assert json.loads((tmp_path / ID / "event.json").read_text())["end"] == record.end


def test_broken_event_file_keeps_the_photos(tmp_path):
    store = Store(tmp_path)
    event(store)
    (tmp_path / ID / "event.json").write_text("{")
    record, = store.load()
    assert record.photos == [(MS, "entry")]


def test_no_way_out_of_the_folder(tmp_path):
    store = Store(tmp_path / "in")
    event(store)
    (tmp_path / "secret.hap").write_text("x")
    assert store.path(ID, photo_name(MS, "entry"))
    for record, name in (("..", "secret.hap"), (ID, "../../../secret.hap"), (ID, "event.json"), ("2026-12-28/..", photo_name(MS, "entry")), (ID + "\n", photo_name(MS, "entry"))):
        assert store.path(record, name) is None
    store.delete("../in")
    assert (tmp_path / "in").exists()
    store.delete(ID)
    assert not (tmp_path / "in" / "2026-12-28").exists()


def test_old_and_too_many_go_first_the_running_one_stays():
    now, day = 100 * 86400.0, 86400.0
    records = [Record(str(n), now - n * day, now - n * day, "door", False, False, [], 10_000_000) for n in (20, 3, 2, 1)]
    index = Index(records)
    assert [r.id for r in index.expired(now, 14, 1000)] == ["20"]
    assert [r.id for r in index.expired(now, 14, 20)] == ["20", "3"]
    assert [r.id for r in index.expired(now, 14, 1, keep=records[3])] == ["20", "3", "2"]
    assert [e["id"] for e in index.between(now - 2.5 * day, now, now)] == ["2", "1"]
