"""Select orders for a scheduled driver pickup."""

from collections.abc import Iterable
from datetime import datetime

from parcel_desk.models import OrderStatus, PickupOrder


def select_pickups(orders: Iterable[PickupOrder], cutoff: datetime) -> list[PickupOrder]:
    """Return eligible orders in ready-time and reference order."""
    eligible = (
        order for order in orders
        if order.status is OrderStatus.READY and order.ready_at <= cutoff
    )
    return sorted(eligible, key=lambda order: (order.ready_at, order.reference))
