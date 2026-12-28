from activity.session import FAST_FOR, GAP, MAX_EVENT, TAIL, Session

BOTH = {"entry", "up"}


def run(session, start, end, why, cameras=BOTH, allowed=BOTH, home=False):
    """One tick each second. Returns (second, camera) of each photo."""
    shots = []
    for now in range(start, end):
        session.tick(now, why, cameras if why else set(), home=home, guard=False)
        for camera in session.due(now, allowed):
            session.event.shot[camera] = now
            shots.append((now, camera))
    return shots


def test_first_photo_at_once_then_every_five_seconds():
    shots = run(Session(), 0, 21, "door", {"entry"})
    assert [t for t, _ in shots] == [0, 5, 10, 15, 20]


def test_slower_after_five_minutes():
    shots = [t for t, c in run(Session(), 0, int(FAST_FOR) + 100, "motion") if c == "up"]
    late = [t for t in shots if t >= FAST_FOR]
    assert len([t for t in shots if t < FAST_FOR]) == 60 and all(b - a == 30 for a, b in zip(late, late[1:]))


def test_tail_after_the_door_closed_then_silence_then_the_end():
    s = Session()
    run(s, 0, 10, "door", {"entry"})
    after = [t for t, _ in run(s, 10, 200, None)]
    assert after and max(after) <= 9 + TAIL
    assert s.event is None


def test_short_pause_is_the_same_event_and_a_long_one_is_not():
    s = Session()
    s.tick(0, "motion", BOTH, home=False, guard=False)
    first = s.event
    assert s.tick(GAP, "motion", BOTH, home=False, guard=False) == (None, None) and s.event is first
    ended, began = s.tick(GAP * 2 + 1, "motion", BOTH, home=False, guard=False)
    assert ended is first and began is s.event


def test_someone_comes_home_no_tail_for_the_other_cameras():
    s = Session()
    run(s, 0, 10, "motion")
    assert {c for _, c in run(s, 10, 30, None, allowed={"entry"})} == {"entry"}


def test_door_makes_a_long_event_fast_again_and_gives_it_its_name():
    s = Session()
    run(s, 0, 1000, "motion")
    assert len([1 for _, c in run(s, 1000, 1060, "door") if c == "entry"]) >= 11
    assert s.event.reason == "door"


def test_an_endless_reason_is_cut_into_events():
    s = Session()
    run(s, 0, int(MAX_EVENT) + 5, "motion")
    assert s.event.start == MAX_EVENT


def test_video_while_photos_are_fast_and_by_hand_all_the_time():
    s = Session()
    run(s, 0, 10, "motion")
    assert s.filming(9, BOTH, False) == BOTH and s.filming(9, {"entry"}, False) == {"entry"}
    assert s.filming(9 + TAIL + 1, BOTH, False) == set()
    run(s, 10, int(FAST_FOR) + 20, "motion")
    assert s.filming(FAST_FOR + 19, BOTH, False) == set() and s.filming(FAST_FOR + 19, BOTH, True) == BOTH


def test_every_camera_has_its_own_first_minutes():
    """Somebody walks downstairs for ten minutes and then comes up: the camera upstairs films too."""
    s = Session()
    for now in range(600):
        s.tick(now, "motion", {"entry"}, home=True, guard=True)
    assert s.filming(599, BOTH, False) == set()
    s.tick(600, "motion", {"up"}, home=True, guard=True)
    assert s.filming(600, BOTH, False) == {"up"} and s.due(600, BOTH) and s.event.start == 0
    # A short pause does not begin anew, a long one does
    for now in range(601, 1000):
        s.tick(now, "motion", {"up"} if not 700 < now < 780 else {"entry"}, home=True, guard=True)
    assert "up" not in s.filming(950, BOTH, False)
    s.tick(1200, None, set(), home=True, guard=True)
