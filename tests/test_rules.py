import pytest
from activity.rules import DOOR, DOOR_LIMIT, MOTION, RECORD, Now, allowed, reason, wanted


@pytest.mark.parametrize("now, why", [
    (Now(home=True), None),
    (Now(home=True, motion=True), None),                      # people at home are never photographed for moving
    (Now(home=True, door_open=True), DOOR),
    (Now(home=True, door_open=True, door_for=DOOR_LIMIT), None),
    (Now(home=False), None),
    (Now(home=False, motion=True), MOTION),
    (Now(home=False, door_open=True, door_for=9999), DOOR),
    (Now(home=True, guard=True, motion=True), MOTION),
    (Now(home=True, record=True), RECORD),
    (Now(home=False, motion=True, door_open=True, record=True, enabled=False), None),
])
def test_reason(now, why):
    assert reason(now) == why


def test_other_cameras_stay_blind_with_people_at_home():
    assert not allowed(Now(home=True, door_open=True), entry=False)
    assert wanted(Now(home=True, door_open=True), entry=True)
    assert allowed(Now(home=False), entry=False)
    assert allowed(Now(home=True, guard=True), entry=False)
    assert allowed(Now(home=True, record=True), entry=False)
    assert not allowed(Now(home=False, enabled=False), entry=True)
