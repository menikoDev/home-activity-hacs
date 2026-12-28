import json
from activity.index import Index
from activity.store import Record, Store, photo_name, video_name

ID = "2026-12-28/101112-ab12"
MS = 1798449072000


def event(store, id_=ID, start=1798449072.0, end=1798449100.0, photos=1):
    r = Record(id_, start, end, "door", False, False)
    store.save_event(r)
    for n in range(photos):
        store.save(id_, photo_name(MS + n, "entry"), b"x" * 100)
        r.waiting[photo_name(MS + n, "entry")] = 100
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


def test_nothing_outside_the_folder_is_deleted(tmp_path):
    store = Store(tmp_path / "in")
    event(store)
    store.delete("../in")
    assert (tmp_path / "in").exists()
    store.delete(ID)
    assert not (tmp_path / "in" / "2026-12-28").exists()


def test_photos_in_the_cloud_stand_in_the_card(tmp_path):
    store = Store(tmp_path)
    saved = event(store, photos=2)
    saved.cloud, saved.photos = {(MS + 5, "c1"), (MS, "entry")}, [(MS, "entry"), (MS + 1, "entry"), (MS + 5, "c1")]
    store.save_event(saved)
    # The first one is in both places: the power went between the card and the file. It is uploaded once more
    assert store.load() == [saved] and saved.size == 200
    assert Index([saved]).oldest(set())[1] == photo_name(MS, "entry")


def test_the_card_of_the_start_is_uploaded_first(tmp_path):
    a = Record("a", 1, 2, "door", False, False, waiting={})
    b = Record("b", 3, 4, "door", False, False, waiting={"1.hap": 1, "end.hap": 1, "start.hap": 1})
    index, skip = Index([a, b]), set()
    order = []
    while found := index.oldest(skip):
        order.append(found[1])
        skip.add((found[0].id, found[1]))
    assert order == ["start.hap", "1.hap", "end.hap"] and index.waiting == 3


def test_an_event_that_was_cut_off_is_not_sure(tmp_path):
    store = Store(tmp_path)
    event(store, end=None)
    assert store.load()[0].sure is False and store.load()[0].sure is False


def test_old_and_too_many_go_first_the_running_one_stays():
    now, day = 100 * 86400.0, 86400.0
    records = [Record(str(n), now - n * day, now - n * day, "door", False, False, waiting={"x": 10_000_000}) for n in (20, 3, 2, 1)]
    index = Index(records)
    assert [r.id for r in index.expired(now, 14, 1000)] == ["20"]
    assert [r.id for r in index.expired(now, 14, 20)] == ["20", "3"]
    assert [r.id for r in index.expired(now, 14, 1, keep=(records[3],))] == ["20", "3", "2"]
    assert [e["id"] for e in index.between(now - 2.5 * day, now, now)] == ["2", "1"]


def test_video_survives_a_restart_and_its_name_says_everything(tmp_path):
    store = Store(tmp_path)
    r = event(store, end=None)
    for ms, length in ((MS - 6000, 4000), (MS - 2000, 4100), (MS + 2100, 3900)):
        name = video_name(ms, "c1", length)
        store.save(ID, name, b"v" * 50)
    store.save(ID, video_name(MS, "c2", 2000), b"v")
    r, = store.load()
    assert r.video == [(MS - 6000, "c1", 4000), (MS - 2000, "c1", 4100), (MS, "c2", 2000), (MS + 2100, "c1", 3900)]
    assert r.end == (MS + 6000) / 1000 and r.seconds() == 12 and len(r.waiting) == 5
    r.add(video_name(MS, "c2", 2000), cloud=True); r.sent = 77
    store.save_event(r); store.forget(ID, video_name(MS, "c2", 2000))
    again, = store.load()
    assert again.video == r.video and again.in_cloud(video_name(MS, "c2", 2000)) and not again.in_cloud(video_name(MS + 2100, "c1", 3900)) and again.sent == 77
    assert not again.in_cloud("../event.json")


def test_pieces_that_come_in_another_order_stand_in_order():
    r = Record(ID, 1798449072.0, None, "door", False, False)
    for ms in (MS + 4000, MS, MS + 2000, MS):
        r.add(video_name(ms, "c1", 2000))
        r.add(photo_name(ms, "c1"))
    assert [v[0] for v in r.video] == [p[0] for p in r.photos] == [MS, MS + 2000, MS + 4000]


def test_two_cameras_save_the_same_event_at_once(tmp_path):
    from concurrent.futures import ThreadPoolExecutor

    store = Store(tmp_path)
    record = Record("2026-12-28/094311-abcd", 1.0, None, "motion", True, True)
    with ThreadPoolExecutor(8) as pool:
        for job in [pool.submit(store.save_event, record) for _ in range(400)]:
            job.result()
    assert [file.name for file in (tmp_path / record.id).iterdir()] == ["event.json"]
