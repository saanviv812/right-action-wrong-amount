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
| Rules agree with 37 of 37 covered correct amounts on open requests; 15 dispute figures have no rule | `python src/verify_rules_on_open.py` | `results/rule_check_open.json` |
| 27 published runs, 8,023 conversations on open requests | `python src/fetch_published_calls.py open`, then `python src/score_replay.py open` | `results/replay_open.json` |
| Credits: 753 wrong (651 stopped, 98 allowed, 4 without a rule), 915 correct (0 stopped; 21 different payments, so the 95% range goes up to 16%), 56 with no match (3 stopped, $3,934.62) | same | same, `money_moving` |
| The check decided on 1,712 of 2,501 accepted calls that moved money (68%). No rule: 387 card payments, 363 transfers, 39 credits | same | same, `coverage` |
| 98 wrong credits were allowed, all where the policy has two readings, largest gap $3.00. 27 later credits to the same account ($4,547.00) are counted apart, and the whole gate holds all 27. It holds no correct credit | same | same |
| Size of errors: 490 too much ($10,786.80), 263 too little ($2,754.70), $13,541.50 together, $13,266.26 stopped, middle error $3 | same | same, `size_of_errors` |
| With 20 requests, a gain of about 30 points (two tries) or 40 points (one try) is needed for an 80% chance of noticing it | `python src/power.py` | `results/power.json` |
| Check two raised something in 82 of 5,697 failed and 11 of 2,326 solved open conversations | `python src/score_check_two.py open` | `results/check_two_open.json` |

## How to read these numbers
- Labelling is an automated pipeline: two separate passes of the same LLM over the same sheets, and a third that settles disagreements. Code had already marked the exact dollar differences on the sheets. The agreement rate measures how consistent the passes are.
- The 40 are failed conversations of Qwen 3.8 Max, one per request. They show what goes wrong when it fails, not how often it fails.
- The 9 conversations with a wrong dollar value are found by code, which compares a field only when the agent filled it in. In one more (041) the agent left the field out. The 7 labelled "wrong amount" are those where it was the first mistake in time.
- The open replay uses the requests on which the rules were confirmed, so it is always labelled "open requests". The locked requests give the final result.
- One unit is the first accepted amount on one account, card or payment in one conversation. The 1,668 matched credits come from 11 requests, so they are repeated cases and not 1,668 different problems. The 95% range counts each different payment once.
