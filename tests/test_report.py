from activity.report import gaps, motion, times_on

H = [(0, "off"), (110, "on"), (120, "off"), (130, "on"), (140, "unavailable"), (150, "on"), (160, "off"), (900, "on")]


def test_times():
    assert times_on(H, 100, 500) == [110, 130]
    assert times_on([(0, "on"), (110, "on")], 100, 500) == []
    assert times_on([(120, "on")], 100, 500) == []  # nothing is known about before


def test_gaps():
    h = [(0, "off"), (1000, "unavailable"), (1100, "off"), (2000, "unknown"), (2100, "unavailable"), (2600, "on"), (5000, "unavailable")]
    assert gaps(h, 100, 6000) == [(2000, 2600), (5000, 6000)]
    assert gaps(h, 100, 6000, (2050,)) == [(5000, 6000)]
    assert gaps(h, 100, 6000, (4990,)) == [(2000, 2600), (5000, 6000)]  # it never came back
    assert gaps([(0, "unavailable")], 100, 6000) == [(100, 6000)]
    assert gaps([], 100, 6000) == []


def test_motion():
    a, b = [(0, "off"), (200, "on"), (300, "off")], [(0, "off"), (210, "on"), (310, "off"), (400, "on")]
    assert motion({"Kitchen": [a, b], "Bath": [[(0, "off")]], "Entry": [[(0, "off"), (150, "on"), (160, "off"), (170, "on"), (180, "off"), (190, "on")]]}, 100, 500) == [
        {"room": "Entry", "count": 3, "first": 150, "last": 190}, {"room": "Kitchen", "count": 2, "first": 200, "last": 400}]
