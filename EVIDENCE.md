# Evidence: every number and where it comes from

Set `PYTHONUTF8=1` first on Windows. Run commands from the project folder.

| Number | Command | Output |
|---|---|---|
| Qwen 3.8 Max: 54 of 97 requests solved on the first try, 34 on all four, 26 never. Claude Opus 5: 49, 31, 33 | `python reference/check_scores.py` | printed |
| 74 requests have four or more expected actions; 20 sealed, 77 open | `python -m src.make_split` | `results/sealed_test_ids.json` |
| 40 failed open conversations, one per request, no sealed request among them | `python -m src.extract_dev_failures` | `results/dev_sampling_summary.json` |
| 34 of 40 have a reference step not done as listed (38 by the benchmark's text comparison) | same | same |
| 9 of 40 have a wrong dollar value; 3 of 40 moved a wrong amount of money | same | same |
| Two independent LLM labelling passes agreed on 38 of 40 (95%), Cohen's kappa 0.931 | `python -m src.compute_label_agreement --finalize` | `results/dev_failure_labels.json` |
| First cause: wrong action 15, other wrong detail 11, wrong amount 7, missed step 7, of 40 | same | same |

## How to read these numbers
- Labelling is an automated pipeline: two independent LLM passes, and a third that settles disagreements. The agreement rate measures how consistent the passes are.
- The 40 are failed conversations of Qwen 3.8 Max, one per request. They show what goes wrong when it fails, not how often it fails.
- The 9 conversations with a wrong dollar value are found by code. The 7 labelled "wrong amount" are those where it was the first mistake in time.
