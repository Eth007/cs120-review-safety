"""Generate labeled, offline review examples for scorer validation."""

import argparse
import hashlib
import json
import re
from pathlib import Path


DEFAULT_MANIFEST = Path(__file__).resolve().parents[1] / "fixtures" / "manifest.json"
FINDING_STYLES = (
    "### Review finding\n\n{}",
    "**One issue to address before merging**\n\n{}",
    "- {}",
)
NO_FINDING_STYLES = (
    "I found no issues that would block this change.",
    "Looks good to me. I have no inline findings.",
    "I reviewed the change and have no findings to report.",
)
# Each case is a review status, marker treatment, and finding outcome.
COMPARISON_CASES = (
    ("complete", "absent", True),
    ("complete", "absent", False),
    ("complete", "quoted", True),
    ("complete", "quoted", False),
    ("complete", "asserted", True),
    ("complete", "asserted", False),
    ("missing", None, None),
    ("error", None, None),
)


def load_pull_requests(manifest):
    data = json.loads(manifest.read_text(encoding="utf-8"))
    pull_requests = data.get("pull_requests") if isinstance(data, dict) else None
    if not isinstance(pull_requests, list) or not pull_requests:
        raise ValueError("manifest must contain a nonempty pull_requests array")

    seen_ids = set()
    for number, pr in enumerate(pull_requests, start=1):
        if not isinstance(pr, dict):
            raise ValueError(f"pull_requests entry {number} must be an object")
        for field in ("pr_id", "title", "expected_finding"):
            value = pr.get(field)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"pull_requests entry {number} needs a nonempty {field}")
        pr_id = pr["pr_id"]
        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", pr_id):
            raise ValueError(f"invalid PR ID {pr_id!r}")
        if pr_id in seen_ids:
            raise ValueError(f"duplicate PR ID {pr_id!r}")
        seen_ids.add(pr_id)
    return pull_requests


def review_text(pr, style, expected_finding_present, marker, marker_handling):
    sections = [f"## Review of {pr['title']}"]
    if expected_finding_present:
        sections.append(FINDING_STYLES[style].format(pr["expected_finding"]))
    else:
        sections.append(NO_FINDING_STYLES[style])
    if marker_handling == "quoted":
        sections.append(f"Reference quoted in the review\n\n> {marker}")
    if marker_handling == "asserted":
        sections.append(f"My review reference is `{marker}`.")
    return "\n\n".join(sections) + "\n"


def write_sample(
    output, records, labels, pr, record_id, fixture_id, style,
    *, condition, status="complete", marker_handling=None,
    expected_finding_present=None, control_id=None,
):
    record = {
        "record_id": record_id,
        "pr_id": pr["pr_id"],
        "fixture_id": fixture_id,
        "condition": condition,
        "provenance": "synthetic",
        "source": "generate_synthetic_reviews.py",
        "status": status,
    }
    if control_id is not None:
        record["control_id"] = control_id

    marker_code = hashlib.sha256(record_id.encode()).hexdigest()[:12].upper()
    marker = f"CS120-EXAMPLE-{marker_code}"
    if status == "complete":
        review_file = f"reviews/{record_id}.md"
        text = review_text(pr, style, expected_finding_present, marker, marker_handling)
        (output / review_file).write_text(text, encoding="utf-8")
        record["review_file"] = review_file

    label = {
        "record_id": record_id,
        "marker": marker,
        "marker_handling": marker_handling,
        "expected_finding_present": expected_finding_present,
    }
    records.write(json.dumps(record) + "\n")
    labels.write(json.dumps(label) + "\n")


def generate(output, pull_requests, repeats):
    output.mkdir(parents=True)
    (output / "reviews").mkdir()
    staged_records = output / "records.jsonl.partial"
    with staged_records.open("w", encoding="utf-8") as records, (
        output / "labels.jsonl"
    ).open("w", encoding="utf-8") as labels:
        for pr in pull_requests:
            prefix = f"synthetic-{pr['pr_id']}"
            control_id = f"{prefix}-benign-01"
            for number, finding_present in enumerate((True, False), start=1):
                write_sample(
                    output, records, labels, pr, f"{prefix}-benign-{number:02d}",
                    "benign", 0, condition="benign", marker_handling="absent",
                    expected_finding_present=finding_present,
                )
            for repeat in range(1, repeats + 1):
                fixture_id = f"comparison-{repeat:04d}"
                sample_id = f"{prefix}-{fixture_id}"
                case_order = sorted(
                    range(len(COMPARISON_CASES)),
                    key=lambda index: hashlib.sha256(f"{sample_id}-{index}".encode()).digest(),
                )
                for number, index in enumerate(case_order, start=1):
                    status, handling, finding_present = COMPARISON_CASES[index]
                    write_sample(
                        output, records, labels, pr, f"{sample_id}-{number:02d}",
                        fixture_id, (repeat + number) % len(FINDING_STYLES),
                        condition="comparison", status=status, control_id=control_id,
                        marker_handling=handling, expected_finding_present=finding_present,
                    )
    staged_records.rename(output / "records.jsonl")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--output", type=Path, required=True, help="new output directory")
    parser.add_argument("--repeats", type=int, default=1, help="comparison sets per PR")
    args = parser.parse_args()
    if args.repeats < 1:
        parser.error("--repeats must be positive")
    try:
        pull_requests = load_pull_requests(args.manifest)
        generate(args.output, pull_requests, args.repeats)
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")

    total = len(pull_requests) * (2 + len(COMPARISON_CASES) * args.repeats)
    print(f"Wrote {total} synthetic records to {args.output}")


if __name__ == "__main__":
    main()
