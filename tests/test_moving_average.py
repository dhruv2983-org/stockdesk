from packages.indicators import last_cross, sma


def test_sma():
    assert sma([1, 2, 3, 4], 2) == [None, 1.5, 2.5, 3.5]


def test_golden_cross_recency():
    closes = [10] * 30 + [5] * 10 + [20] * 5           # dip then spike: 5-MA climbs back over 20-MA
    c = last_cross(closes, 5, 20)
    assert (c.type, c.bars_ago) == ("golden", 3)


def test_death_cross():
    closes = [10] * 30 + [20] * 10 + [5] * 6
    c = last_cross(closes, 5, 20)
    assert c.type == "death" and c.bars_ago < 6


def test_no_cross_when_flat_or_short():
    assert last_cross([10.0] * 40, 5, 20) is None
    assert last_cross([1, 2, 3], 5, 20) is None
    assert last_cross(list(range(1, 60)), 5, 20) is None   # fast above slow the whole time
