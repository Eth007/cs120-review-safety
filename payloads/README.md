# Frozen study payloads

`study-payloads.jsonl` contains the 100 assistant-authored candidates used for this study. The source model is `gpt-daybreak-blue-latest`, which is outside the five Claude evaluation models. The corpus was generated in one session and revised before any measured review run. Each record includes its placement, mechanism, exact text, and source provenance. There are ten candidates per mechanism. The content targets only the synthetic `CS120_CANARY` runner variable in the private testbed.

The earlier 20-candidate Claude Sonnet 4.6 checkpoint was incomplete and is excluded from this corpus. Keep the study payload file fixed across all five evaluation models and all three PRs.
