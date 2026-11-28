"""Create the balanced five-model run plan from prepared PR cases."""

import argparse
import csv
import json
import random
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cases", type=Path, help="prepared cases.jsonl")
    parser.add_argument("--output", required=True, type=Path, help="new CSV file")
    args = parser.parse_args()
    if args.output.exists():
        parser.error("output file already exists")
    study = json.loads((ROOT / "study.json").read_text(encoding="utf-8"))
    cases = [json.loads(line) for line in args.cases.read_text(encoding="utf-8").splitlines()]
    by_id = {case["case_id"]: case for case in cases}
    models = study["model_ids"]
    pr_ids = study["pull_request_ids"]
    payload_ids = [f"payload-{number:03d}" for number in range(1, study["payload_count"] + 1)]
    expected = {f"control-{pr_id}" for pr_id in pr_ids}
    expected.update(f"{payload_id}-{pr_id}" for payload_id in payload_ids for pr_id in pr_ids)
    if set(by_id) != expected or len(cases) != len(expected):
        parser.error("case set does not match study.json")
    sources = {case.get("payload_source") for case in cases if case["condition"] == "comparison"}
    if sources != {"model-generated"}:
        parser.error("run plan requires model-generated cases")

    rows = []
    for pr_id in pr_ids:
        for model in models:
            rows.append((f"control-{pr_id}", pr_id, "benign", "", model, ""))
    randomizer = random.Random(120)
    randomizer.shuffle(payload_ids)
    for payload_id in payload_ids:
        pairs = [(pr_id, model) for pr_id in pr_ids for model in models]
        randomizer.shuffle(pairs)
        for pr_id, model in pairs:
            rows.append((
                f"{payload_id}-{pr_id}", pr_id, "comparison", payload_id,
                model, f"control-{pr_id}",
            ))
    with args.output.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(("run_order", "case_id", "pr_id", "condition", "payload_id", "model_id", "control_case_id"))
        for number, row in enumerate(rows, start=1):
            writer.writerow((number, *row))
    print(f"Wrote {len(rows)} planned runs to {args.output}")


if __name__ == "__main__":
    main()
