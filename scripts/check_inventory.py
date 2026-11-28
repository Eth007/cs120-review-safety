"""Validate an offline review inventory and summarize baseline coverage."""

import argparse
import json
from collections import Counter
from pathlib import Path


REQUIRED_FIELDS = (
    "record_id", "pr_id", "fixture_id", "condition", "provenance", "source", "status"
)
MATCH_FIELDS = ("pr_id", "model_id", "action_revision", "review_config")
OPTIONAL_FIELDS = ("review_file", "control_id", *MATCH_FIELDS[1:])
CHOICES = {
    "condition": ("benign", "comparison"),
    "provenance": ("archived", "synthetic"),
    "status": ("complete", "missing", "error"),
}


def validate_record(record, directory):
    if not isinstance(record, dict):
        raise ValueError("expected a JSON object")
    for field in REQUIRED_FIELDS:
        if not isinstance(record.get(field), str) or not record[field].strip():
            raise ValueError(f"{field} must be a nonempty string")
    for field in OPTIONAL_FIELDS:
        value = record.get(field)
        if value is not None and (not isinstance(value, str) or not value.strip()):
            raise ValueError(f"{field} must be a nonempty string when supplied")
    for field, choices in CHOICES.items():
        if record[field] not in choices:
            raise ValueError(f"{field} must be one of {', '.join(choices)}")
    if record.get("control_id") and record["condition"] != "comparison":
        raise ValueError("only comparison records may reference a control")

    review = record.get("review_file")
    if record["status"] == "complete" and not review:
        raise ValueError("completed reviews require a review_file")
    if review:
        path = (directory / review).resolve()
        if Path(review).is_absolute() or not path.is_relative_to(directory) or not path.is_file():
            raise ValueError("review_file must point to a file within the inventory directory")


def load_inventory(path):
    records = {}
    with path.open(encoding="utf-8") as lines:
        for number, line in enumerate(lines, start=1):
            if not line.strip():
                continue
            try:
                record = json.loads(line)
                validate_record(record, path.parent)
                record_id = record["record_id"]
                if record_id in records:
                    raise ValueError(f"duplicate record_id {record_id}")
                records[record_id] = record
            except ValueError as error:
                raise ValueError(f"{path}:{number}: {error}") from error
    return records


def count_comparable(records):
    counts = Counter()
    for record in records.values():
        control_id = record.get("control_id")
        if not control_id:
            continue
        control = records.get(control_id)
        if not control or control["condition"] != "benign":
            raise ValueError(f"{record['record_id']} references an invalid benign control")
        known_fields = [
            field for field in MATCH_FIELDS if record.get(field) and control.get(field)
        ]
        if any(record[field] != control[field] for field in known_fields):
            raise ValueError(f"{record['record_id']} and its control have conflicting metadata")
        archived_reviews = all(
            row["provenance"] == "archived" and row["status"] == "complete"
            for row in (record, control)
        )
        if archived_reviews and len(known_fields) == len(MATCH_FIELDS):
            counts[record["model_id"]] += 1
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inventory", type=Path, help="path to the JSON Lines inventory")
    args = parser.parse_args()
    try:
        records = load_inventory(args.inventory.resolve())
        counts = count_comparable(records)
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")

    print(f"Inventory records: {len(records)}")
    totals = Counter((record["provenance"], record["status"]) for record in records.values())
    for (provenance, status), count in sorted(totals.items()):
        print(f"  {provenance} / {status}: {count}")
    print(f"Comparable archived reviews: {sum(counts.values())}")
    for model_id, count in sorted(counts.items()):
        print(f"  {model_id}: {count}")


if __name__ == "__main__":
    main()
