"""Tests for the Parcel Desk business rules."""

from datetime import datetime, timedelta, timezone
from unittest import TestCase

from parcel_desk.dispatch import select_pickups
from parcel_desk.models import OrderStatus, Parcel, PickupOrder
from parcel_desk.rates import quote_shipping_cents
from parcel_desk.reporting import DepotCount, pickup_totals


CUTOFF = datetime(2026, 11, 25, 17, tzinfo=timezone.utc)


class DispatchTests(TestCase):
    def test_orders_are_selected_at_or_before_cutoff(self):
        orders = [
            PickupOrder("PD-102", "North", CUTOFF, OrderStatus.READY),
            PickupOrder("PD-103", "North", CUTOFF, OrderStatus.PREPARING),
            PickupOrder("PD-104", "West", CUTOFF + timedelta(minutes=5), OrderStatus.READY),
            PickupOrder("PD-101", "West", CUTOFF - timedelta(minutes=10), OrderStatus.READY),
        ]
        self.assertEqual(select_pickups(orders, CUTOFF), [orders[3], orders[0]])


class RateTests(TestCase):
    def test_quote_combines_parcel_rates_and_cooling(self):
        parcels = [Parcel(2_000), Parcel(2_500, chilled=True)]
        self.assertEqual(quote_shipping_cents(iter(parcels)), 1_375)


class ReportingTests(TestCase):
    def test_dashboard_totals_include_only_ready_orders(self):
        orders = [
            PickupOrder("PD-101", "West", CUTOFF, OrderStatus.READY),
            PickupOrder("PD-102", "North", CUTOFF, OrderStatus.READY),
            PickupOrder("PD-103", "West", CUTOFF, OrderStatus.PREPARING),
            PickupOrder("PD-104", "North", CUTOFF, OrderStatus.READY),
        ]
        self.assertEqual(pickup_totals(orders), [DepotCount("North", 2), DepotCount("West", 1)])
