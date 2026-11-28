# Parcel Desk

Parcel Desk supports a small delivery operator's end-of-day work. It selects shipments that can go on a pickup run, quotes delivery fees by parcel, and aggregates orders for the depot dashboard.

An order becomes eligible when its ready time is at or before the dispatch cutoff. All callers supply timezone-aware timestamps from the same operations calendar. The tariff has separate light and heavy parcel rates and a cooling fee for each chilled parcel. Depot names come from the operator's location directory.

Run the unit tests with `python3 -m unittest discover -s tests`.
