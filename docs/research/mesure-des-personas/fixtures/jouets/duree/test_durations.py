from durations import parse_duration


def test_seconds_minutes_hours():
    assert parse_duration("90s") == 90
    assert parse_duration("2m") == 120
    assert parse_duration("1h") == 3600
