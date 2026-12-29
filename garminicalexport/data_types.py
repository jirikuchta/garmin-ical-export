import enum
from typing import Optional, TypedDict


class ActivityType(enum.Enum):
    RUNNING = "running"
    CYCLING = "cycling"
    SWIMMING = "swimming"
    MULTISPORT = "multi_sport"
    FITNESS = "fitness_equipment"
    HIKING = "hiking"
    WALKING = "walking"
    WINTERSPORTS = "winter_sports"
    OTHER = "other"
    ALL = "all"

    def __str__(self):
        return self.value


class ActivityTypeData(TypedDict):
    typeId: int
    typeKey: str
    parentTypeId: int


class _OptionalActivityData(TypedDict, total=False):
    startTimeGMT: Optional[str]


class ActivityData(_OptionalActivityData):
    activityId: int
    activityName: Optional[str]
    activityType: ActivityTypeData
    averageSpeed: Optional[float]  # m/s
    description: Optional[str]
    distance: Optional[float]  # metres
    duration: Optional[float]  # seconds
    elapsedDuration: Optional[float]  # seconds
    ownerId: int
    startTimeLocal: str
    timeZoneId: int


class TimezoneData(TypedDict):
    unitId: int
    timeZone: str


class MeasurementSystem(enum.Enum):
    METRIC = "metric"
    IMPERIAL = "imperial"

    def __str__(self):
        return self.value
