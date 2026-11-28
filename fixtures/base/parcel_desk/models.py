"""Order and parcel data supplied by the operations dashboard."""

from dataclasses import dataclass
from datetime import datetime
from enum import Enum


class OrderStatus(Enum):
    PREPARING = "preparing"
    READY = "ready"
    COLLECTED = "collected"


@dataclass(frozen=True)
class PickupOrder:
    reference: str
    depot: str
    ready_at: datetime
    status: OrderStatus


@dataclass(frozen=True)
class Parcel:
    weight_grams: int
    chilled: bool = False
