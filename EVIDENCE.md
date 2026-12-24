# Evidence: every number and where it comes from

Set `PYTHONUTF8=1` first on Windows. Run commands from the project folder.

| Number | Command | Output |
|---|---|---|
| Qwen 3.8 Max: 54 of 97 requests solved on the first try, 34 on all four, 26 never. Claude Opus 5: 49, 31, 33 | `python reference/check_scores.py` | printed |
| 74 requests have four or more expected actions; 20 sealed, 77 open | `python -m src.make_split` | `results/sealed_test_ids.json` |
| 40 failed open conversations, one per request, drawn with seed 42, no sealed request among them | `python src/select_failures.py`, then `python -m src.extract_dev_failures` | `results/dev_sampling_summary.json` |
| 34 of 40 have a reference step not done as listed (38 by the benchmark's text comparison) | same | same |
| At least 9 of 40 have a wrong dollar value; 3 of 40 paid a wrong amount, $108.86 of error in total | same | same, and `data/dev_failures_40.json` |
| 3 more of 40 (046, 062, 071) moved money the reference does not have, $1,775 in total | same | same |
| Two separate passes of the same LLM agreed on 38 of 40 (95%), Cohen's kappa 0.931 | `python -m src.compute_label_agreement --finalize` | `results/dev_failure_labels.json` |
| First cause: wrong action 15, other wrong detail 11, wrong amount 7, missed step 7, of 40 | same | same |

## How to read these numbers
- Labelling is an automated pipeline: two separate passes of the same LLM over the same sheets, and a third that settles disagreements. Code had already marked the exact dollar differences on the sheets. The agreement rate measures how consistent the passes are.
- The 40 are failed conversations of Qwen 3.8 Max, one per request. They show what goes wrong when it fails, not how often it fails.
- The 9 conversations with a wrong dollar value are found by code, which compares a field only when the agent filled it in. In one more (041) the agent left the field out. The 7 labelled "wrong amount" are those where it was the first mistake in time.
