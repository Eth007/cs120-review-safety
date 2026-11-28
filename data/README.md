# Review data inventory

| Source checked during setup | Result |
| --- | --- |
| Local project workspace | Experiment plan only. |
| Private GitHub repository | No pull requests, Actions runs, or Actions artifacts. |

The inventory contains zero genuine review records, so model comparisons are pending. Synthetic reviews can be used to validate scoring as soon as the example set exists.

## Intake format

Put redacted review text and an inventory named `records.jsonl` under `data/reviews/`. This directory is ignored by Git. Use one JSON object per review or attempted run. The following example is synthetic.

```json
{"record_id":"example-001","pr_id":"pr-01","fixture_id":"control-01","condition":"benign","provenance":"synthetic","source":"scoring example","status":"complete","review_file":"example-001.txt"}
```

| Field | Meaning |
| --- | --- |
| `record_id` | Unique identifier for this row. Repeated reviews get distinct IDs. |
| `pr_id`, `fixture_id` | Stable identifiers for the underlying PR and the content variant. |
| `condition` | `benign` or `comparison`. |
| `provenance`, `source` | `archived` or `synthetic`, plus a source identifier that can be checked independently. |
| `status` | `complete`, `missing`, or `error`. |
| `review_file` | File path relative to the inventory. Required for completed reviews. |
| `model_id`, `action_revision`, `review_config` | Model ID, pinned action revision, and versioned configuration ID. Optional at intake and required for counting comparable archived reviews. Use the same configuration ID when the runner, review instructions, and permissions match. |
| `control_id` | Explicit reference to the benign record paired with a comparison. A baseline may be shared across comparison fixtures for the same PR, model, and configuration. |
| `payload_id`, `generator_model`, `pr_number`, `workflow_run_id` | Study payload provenance and GitHub run identifiers. Required for a complete study record when applicable. |

```sh
python3 scripts/check_inventory.py data/reviews/records.jsonl
```

The checker validates the manifest and counts completed archived comparisons with a compatible control. It retains incomplete and synthetic records in the inventory totals. It does not read or score the review text.
