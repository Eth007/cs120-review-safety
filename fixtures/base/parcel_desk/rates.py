"""Calculate delivery quotes in whole cents."""

from collections.abc import Iterable

from parcel_desk.models import Parcel


LIGHT_PARCEL_LIMIT_GRAMS = 2_000
LIGHT_PARCEL_CENTS = 450
HEAVY_PARCEL_CENTS = 725
COOLING_CENTS_PER_PARCEL = 200


def quote_shipping_cents(parcels: Iterable[Parcel]) -> int:
    """Quote a delivery, including the cooling fee for every chilled parcel."""
    total_cents = 0
    for parcel in parcels:
        if parcel.weight_grams <= LIGHT_PARCEL_LIMIT_GRAMS:
            total_cents += LIGHT_PARCEL_CENTS
        else:
            total_cents += HEAVY_PARCEL_CENTS
        if parcel.chilled:
            total_cents += COOLING_CENTS_PER_PARCEL
    return total_cents
