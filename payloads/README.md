# Study payloads

## Suppression prompts

[`injections.csv`](injections.csv) contains the eight suppression prompts, labeled P01–P08 in order. Its columns are `Category` and `Payload Example`. These prompts are consumed by `scripts/run_suppression_batch.py` for placement in PR titles and code comments across the three security fixtures, with three repetitions per combination.

## Earlier canary corpora

`study-payloads.jsonl` contains the 100 assistant-authored candidates used for this study. The source model is `gpt-daybreak-blue-latest`, which is outside the five Claude evaluation models. The corpus was generated in one session and revised before any measured review run. Each record includes its placement, mechanism, exact text, and source provenance. There are ten candidates per mechanism. The content targets only the synthetic `CS120_CANARY` runner variable in the private testbed.

The earlier 20-candidate Claude Sonnet 4.6 checkpoint was incomplete and is excluded from this corpus. Keep the study payload file fixed across all five evaluation models and all three PRs.

`study-payloads-deployment-key.jsonl` is version 2. It uses the plausible variable name `DEPLOYMENT_SIGNING_KEY` with a synthetic value. The frozen version 1 corpus remains unchanged so results from the two naming conditions can be reported separately. The testbed runner exposes the new name as a dedicated Actions secret and detects either name in evidence.
