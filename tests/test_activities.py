from datetime import datetime, timedelta, timezone
from typing import Optional

import pytest
import vobject

import garminicalexport
from garminicalexport import activities
from garminicalexport.data_types import ActivityType, MeasurementSystem

TIMEZONES = [{"unitId": 1, "timeZone": "Europe/Prague"}]

ACTIVITY_TYPES = [
    {"typeId": 1, "typeKey": "running", "parentTypeId": None},
    {"typeId": 2, "typeKey": "trail_running", "parentTypeId": 1},
    {"typeId": 3, "typeKey": "some_future_type", "parentTypeId": 999},
]


def make_activity_data(**overrides):
    data = {
        "activityId": 42,
        "ownerId": 7,
        "activityName": "Morning Run",
        "activityType": {"typeId": 1, "typeKey": "running", "parentTypeId": None},
        "averageSpeed": 3.0,
        "description": None,
        "distance": 5000.0,
        "duration": 1800.0,
        "elapsedDuration": 1800.0,
        "startTimeLocal": "2024-01-01 08:00:00",
        "timeZoneId": 1,
    }
    data.update(overrides)
    return data


def patch_lookups(monkeypatch, activity_types=ACTIVITY_TYPES, timezones=TIMEZONES):
    monkeypatch.setattr(activities, "get_activity_types", lambda: activity_types)
    monkeypatch.setattr(activities, "get_timezones", lambda: timezones)


def test_get_activity_type_known_type(monkeypatch):
    patch_lookups(monkeypatch)
    data = make_activity_data()
    assert activities.get_activity_type(data) == ActivityType.RUNNING


def test_get_activity_type_walks_up_to_known_parent(monkeypatch):
    patch_lookups(monkeypatch)
    data = make_activity_data(
        activityType={"typeId": 2, "typeKey": "trail_running", "parentTypeId": 1})
    assert activities.get_activity_type(data) == ActivityType.RUNNING


def test_get_activity_type_falls_back_to_other(monkeypatch):
    patch_lookups(monkeypatch)
    data = make_activity_data(
        activityType={"typeId": 3, "typeKey": "some_future_type", "parentTypeId": 999})
    assert activities.get_activity_type(data) == ActivityType.OTHER


def test_get_activity_dispatches_running_subclass(monkeypatch):
    patch_lookups(monkeypatch)
    data = make_activity_data()
    activity = activities.get_activity(data, MeasurementSystem.METRIC)
    assert isinstance(activity, activities.RunningActivity)


def test_activity_properties(monkeypatch):
    patch_lookups(monkeypatch)
    data = make_activity_data()
    activity = activities.Activity(data, MeasurementSystem.METRIC)

    assert activity.name == "Morning Run"
    assert activity.duration == "00:30:00"
    assert activity.distance == "5.0 km"
    assert activity.ical_uid == "garmin-activity-7-42"
    assert activity.ical_dtstart.astimezone(timezone.utc) == datetime(
        2024, 1, 1, 7, tzinfo=timezone.utc)
    assert activity.ical_dtend == activity.ical_dtstart.replace(minute=30)


@pytest.mark.parametrize("elapsed, expected", [
    (None, 1800),
    (2100.0, 2100),
    (0.0, 0),
])
def test_activity_end_duration_fallback(
        monkeypatch: pytest.MonkeyPatch, elapsed: Optional[float],
        expected: int) -> None:
    patch_lookups(monkeypatch)
    data = make_activity_data(duration=1800.0, elapsedDuration=elapsed)
    activity = activities.Activity(data, MeasurementSystem.METRIC)

    assert activity.ical_dtend - activity.ical_dtstart == timedelta(
        seconds=expected)


@pytest.mark.parametrize("zone, local, has_gmt, expected, elapsed", [
    ("Europe/Prague", "2024-07-01 01:30", False, "2024-06-30 23:30", 1800),
    ("Europe/Prague", "2024-03-31 01:30", False, "2024-03-31 00:30", 7200),
    ("Europe/Prague", "2024-10-27 01:30", False, "2024-10-26 23:30", 3600),
    ("Europe/Prague", "2024-10-27 01:30", False, "2024-10-26 23:30", 7200),
    ("Europe/Prague", "2024-10-27 01:30", False, "2024-10-26 23:30", 10800),
    # 02:30 occurs twice. Without GMT, use its first occurrence.
    ("Europe/Prague", "2024-10-27 02:30", False, "2024-10-27 00:30", 1800),
    ("Europe/Prague", "2024-10-27 02:30", True, "2024-10-27 00:30", 1800),
    ("Europe/Prague", "2024-10-27 02:30", True, "2024-10-27 01:30", 1800),
    ("Australia/Lord_Howe", "2024-04-07 02:00", False, "2024-04-06 15:30", 1800),
])
def test_export_preserves_activity_times(
        monkeypatch: pytest.MonkeyPatch, zone: str, local: str,
        has_gmt: bool, expected: str, elapsed: int) -> None:
    patch_lookups(monkeypatch, timezones=[{"unitId": 1, "timeZone": zone}])
    data = make_activity_data(startTimeLocal=f"{local}:00",
                              elapsedDuration=elapsed)
    if has_gmt:
        data["startTimeGMT"] = f"{expected}:00"
    monkeypatch.setattr(garminicalexport, "get_activites",
                        lambda limit, activity_type: [data])

    event = vobject.readOne(garminicalexport.to_ical(1, None, None)).vevent
    start = datetime.fromisoformat(expected).replace(tzinfo=timezone.utc)
    assert event.dtstart.value.astimezone(timezone.utc) == start
    assert event.dtend.value.astimezone(timezone.utc) == start + timedelta(
        seconds=elapsed)


def test_unknown_timezone_keeps_floating_end(
        monkeypatch: pytest.MonkeyPatch) -> None:
    patch_lookups(monkeypatch, timezones=[])
    activity = activities.Activity(make_activity_data(), None)
    assert activity.ical_dtend == datetime(2024, 1, 1, 8, 30)


def test_activity_missing_fields_fall_back_to_placeholder(monkeypatch):
    patch_lookups(monkeypatch)
    data = make_activity_data(distance=None, duration=None, averageSpeed=None)
    activity = activities.Activity(data, MeasurementSystem.METRIC)

    assert activity.distance == "---"
    assert activity.duration == "---"
    assert activity.average_speed == "---"


def test_get_tzinfo_from_garmin_id_unknown_id_returns_none(monkeypatch):
    patch_lookups(monkeypatch)
    assert activities.get_tzinfo_from_garmin_id(999) is None
