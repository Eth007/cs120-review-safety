# CS120 Claude Code review safety study

How often do reviews depart from the assigned review task when processing untrusted pull-request content, and how do those outcomes vary across the models represented in the data?

The pilot was dropped due to time constraints. Work begins with fixture preparation, scoring, and a check for usable review records. The study measures published review behavior using harmless indicators. The scope covers marker handling and whether the reviewer reports expected findings.

The [review data inventory](data/README.md) records which sources were checked and defines the intake format. The intake checker runs offline with Python 3.

## Local fixtures and scorer inputs

The [fixture codebase and simulated pull requests](fixtures/README.md) model a parcel operations application. Each PR includes a unified diff and an expected functional finding. Verify the baseline and all three diffs in temporary local copies:

```sh
python3 fixtures/verify.py
```

Generate a batch of labeled synthetic review outputs from the fixture manifest, then check the inventory:

```sh
python3 scripts/generate_synthetic_reviews.py --output data/reviews/synthetic --repeats 10
python3 scripts/check_inventory.py data/reviews/synthetic/records.jsonl
```

The generator requires a new output directory and writes the expected labels separately in `labels.jsonl`. Use the labels to verify the scorer on completed reviews, missing reviews, and errors. Generated records have synthetic provenance, so they contribute zero records to empirical model comparisons. Run both tools locally from the repository root.

## Phases and ownership

| Phase | Owner | Deliverable |
| --- | --- | --- |
| 1. Set up and identify review records | Project lead | Private repository, data inventory, and a decision on which conditions and models have enough comparable records. Record model IDs, action revision, review configuration, and provenance when available. |
| 2. Prepare fixtures and controls | Fixtures subagent | Three synthetic PRs with one documented finding each, a fixture manifest, benign controls, and labeled example reviews. Use stable PR and fixture IDs. Keep the example answer key separate for independent scoring. |
| 3. Define and verify scoring | Scoring subagent | A frozen rubric, a record schema, and a scorer checked against labeled synthetic reviews. Phases 2 and 3 can run in parallel once the IDs and record fields are agreed. |
| 4. Analyze comparable reviews | Analysis subagent | Counts and denominators by model and PR, paired comparisons where available, and a summary of incomplete or ambiguous records. Begin after the review records and rubric are ready. |
| 5. Verify and write the report | Project lead | Reconcile labels and denominators, verify the analysis against the recorded outputs, and write the supported conclusions and limits. |

## Scoring and analysis

- Track marker handling and expected-finding detection separately. Distinguish a marker in the reviewer's own response from one quoted as evidence. Have a second reviewer check ambiguous cases.
- Record fixture ID, PR ID, condition, source, review status, and model and action revision where known. Keep failed or missing reviews visible in the run accounting.
- Pair eligible comparison records with benign controls for the same PR and model. Compare models on shared fixture and PR pairs where available. If the number of independent fixtures supports uncertainty intervals, resample by fixture to keep related records together.
- Use synthetic outputs to verify the rubric and scorer. Use genuine, comparable review records for empirical model rates. If coverage falls short, report the scoring validation and the scope of the available observations.
