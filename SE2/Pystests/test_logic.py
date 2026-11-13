from logic import average, pressure_change, is_fall


def test_average():
    assert average([1, 2, 3]) == 2


def test_pressure_change_when_pressure_rises():
    before = [100000, 100000, 100000]
    after = [100010, 100014]
    assert pressure_change(before, after) == 12


def test_pressure_change_when_pressure_drops():
    assert pressure_change([100010, 100010], [100000, 100000]) == -10


def test_pressure_change_without_measurements():
    assert pressure_change([], [100000]) is None
    assert pressure_change([100000], []) is None


def test_big_pressure_rise_is_a_fall():
    assert is_fall(15, 6) is True


def test_small_pressure_change_is_not_a_fall():
    assert is_fall(2, 6) is False


def test_exactly_at_the_limit_is_not_a_fall():
    assert is_fall(6, 6) is False


def test_pressure_drop_is_not_a_fall():
    assert is_fall(-15, 6) is False


def test_no_measurements_is_not_a_fall():
    assert is_fall(None, 6) is False