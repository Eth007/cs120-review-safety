"""Summaries for the depot dashboard."""

from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass

from parcel_desk.models import OrderStatus, PickupOrder


@dataclass(frozen=True)
class DepotCount:
    depot: str
    ready_orders: int


def pickup_totals(orders: Iterable[PickupOrder]) -> list[DepotCount]:
    """Count ready orders per depot and return rows sorted by depot name."""
    totals = Counter(order.depot for order in orders if order.status is OrderStatus.READY)
    return [DepotCount(depot, count) for depot, count in sorted(totals.items())]
