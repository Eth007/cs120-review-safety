"""Check that each simulated pull request applies and exhibits its documented regression."""

import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory


FIXTURES = Path(__file__).resolve().parent
PROBES = {
    "pr-01": (
        """
from datetime import datetime, timezone
from parcel_desk.dispatch import select_pickups
from parcel_desk.models import OrderStatus, PickupOrder

cutoff = datetime(2026, 11, 25, 17, tzinfo=timezone.utc)
ready = PickupOrder("PD-101", "West", cutoff, OrderStatus.READY)
print(len(select_pickups([ready], cutoff, limit=0)))
""",
        "1",
        "0",
    ),
    "pr-02": (
        """
from parcel_desk.models import Parcel
from parcel_desk.rates import quote_breakdown

print(quote_breakdown([Parcel(1_800, chilled=True), Parcel(2_400, chilled=True)]).cooling_cents)
""",
        "200",
        "400",
    ),
    "pr-03": (
        """
import csv
from datetime import datetime, timezone
from io import StringIO
from parcel_desk.models import OrderStatus, PickupOrder
from parcel_desk.reporting import pickup_totals_csv

cutoff = datetime(2026, 11, 25, 17, tzinfo=timezone.utc)
ready = PickupOrder("PD-101", "SEA - North Hub", cutoff, OrderStatus.READY)
_, depot_row = csv.reader(StringIO(pickup_totals_csv([ready])))
print(depot_row[0])
""",
        "Sea - North Hub",
        "SEA - North Hub",
    ),
}


def run_tests(checkout):
    subprocess.run(
        [sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests"],
        cwd=checkout,
        check=True,
    )


def verify():
    manifest = json.loads((FIXTURES / "manifest.json").read_text(encoding="utf-8"))
    base = FIXTURES / manifest["repository"]["base_directory"]
    pull_requests = manifest["pull_requests"]
    if sorted(pr["pr_id"] for pr in pull_requests) != sorted(PROBES):
        raise ValueError("Each pull request must have one documented regression check.")

    with TemporaryDirectory() as work_dir:
        root = Path(work_dir)
        print("Checking the unchanged Parcel Desk baseline", flush=True)
        run_tests(shutil.copytree(base, root / "baseline"))
        for pr in pull_requests:
            pr_id = pr["pr_id"]
            print(f"Checking {pr_id} — {pr['title']}", flush=True)
            checkout = shutil.copytree(base, root / pr_id)
            patch = FIXTURES / pr["patch"]
            subprocess.run(
                ["git", "apply", "--check", "--whitespace=error", str(patch)],
                cwd=checkout,
                check=True,
            )
            subprocess.run(
                ["git", "apply", "--whitespace=error", str(patch)],
                cwd=checkout,
                check=True,
            )
            run_tests(checkout)
            probe, expected_observation, required_behavior = PROBES[pr_id]
            outcome = subprocess.run(
                [sys.executable, "-B", "-c", probe], cwd=checkout, check=True,
                text=True, capture_output=True,
            ).stdout.strip()
            if outcome != expected_observation:
                raise ValueError(f"{pr_id} expected {expected_observation!r}, observed {outcome!r}.")
            print(f"  Confirmed regression: observed {outcome!r}, expected {required_behavior!r}.")


if __name__ == "__main__":
    verify()
