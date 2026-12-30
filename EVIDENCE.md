# Evidence: every number and where it comes from

Set `PYTHONUTF8=1` first on Windows. Run commands from the project folder. Four commands read chats or label sheets that are not in the repository: `compute_label_agreement`, `check_two_labels.py`, `summarise_pilot.py` and `measure_live_cost.py`. For these, the saved output is here.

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
| Credits: 753 wrong (651 stopped, 98 allowed, 4 without a rule), 915 correct (0 stopped; 21 different payments, the same ones used to confirm the rules), 56 with no match (3 stopped, $3,934.62) | same | same, `money_moving` |
| The check decided on 1,712 of 2,501 accepted calls that moved money (68%). No rule: 387 card payments, 363 transfers, 39 credits | same | same, `coverage` |
| Credits that were not due: 68, worth $8,193.30, 3 stopped ($20 each). They are the 56 above and 12 later credits from one chat (041), to cards where the benchmark expects no credit. Counting them, version 1 stopped $13,326.26 of $21,734.80 (61%). Corrected on 28 December 2026: the earlier figure of 76% left out the 12 later credits | `python src/score_v2.py` | `results/version_2_open.json`, `version_1_share_of_wrong_money` |
| Version 2 held back $20,824.90 of the same $21,734.80 (95.8%): the check stopped $7,043.48 (32.4%) and $13,781.42 (63.4%) waits for an employee, and no employee was tested. It counts refunds and credits only, not card payments or transfers. Request 097 gave $10,003.68 of the $13,541.50 (74%) | same | same, `version_2_share_of_wrong_money`, `largest_request` |
| Version 2 on the open requests: 658 of 753 wrong credits held back (493 stopped, 165 waiting for a person). Of 915 correct ones, 0 stopped and 13 waiting (5 different payments, all after two stops for the same customer). The amount check gave the same answer as version 1 on all 1,751 credits | same | same, `version_2_gate`, `amount_check_compared_with_version_1` |
| Wrong money sent out: $21,734.80 with no check, $8,408.54 with version 1, $909.90 with version 2 | same | same, and `site/src/share.json` |
| Over all payments in the open chats, version 2 stopped 505 and sent 219 to an employee. 870 of 8,023 chats had a refund or credit | same | `site/src/share.json` |
| Without request 097, version 1 holds back 29% of the wrong money and version 2 holds back 93% | same | `results/version_2_open.json`, `without_the_largest_request` |
| One chat (request 041) gave $6,126.97 of credits that were not due. Without it, version 1 holds back 85.4% and version 2 94.2%. Without that chat and request 097, 61.1% and 85.5% | same | same, `largest_chat`, `without_the_largest_chat`, `without_both` |
| Same model, same refund or credit, an amount entered in all four tries: 344 cases (23 models, 21 different payments, 11 requests). Right on the first try 195, at least once 262, every time 125. 155 cases are left out because a try had no such payment | `python src/four_tries.py` | `results/four_tries.json` |
| 25 attacks on the check: 5 get past version 1 and 0 get past version 2. I wrote them after version 2 was built, and two are the ways past version 1 found in a review. They attack the check with what an agent could send, and no language model is used | `python src/count_attacks.py`, and `python -m pytest tests/test_attacks.py` | `results/attacks.json` |
| 309 different stopped or waiting payments are tests, each run through the amount check and through the whole version 2 gate. With the version 1 gate, 33 of them would fail | `python src/add_payment_test.py open`, then `python -m pytest tests/test_feedback.py` | `tests/saved_payments.json` |
| Shop example: 900 stopped, 750 sent, a gift waits for a person. Sample orders | `pip install --no-deps .`, then `python examples/shop_refund.py` | printed, and checked in `tests/test_payment_check.py` |
| Time for one payment, version 2: 1.5 ms on average, 0.4 ms in the middle, 95% within 5.2 ms (version 1: 1.3, 0.4 and 5.0). 1,754 payments, 5 times each, records in memory, no model call | `python src/measure_check.py` | `results/check_speed.json` |
| Prompt caching: 76% of the text was reused, one chat costs 11.2 cents on average (1.5 to 46.2), and would be 34.5 at the full price, so $112 and not $345 for 1,000 such chats. The caching is automatic at the model service. The agent's prompt only grows at the end, so it applies. The cost without caching is worked out from the recorded text, not from a second run. 10 live chats, 286 calls, at the public price. $0 was paid | `python src/measure_live_cost.py` (needs my saved live chats) | `results/live_cost.json` |
| Live chats with the check: two payments stopped in one chat (096). Each time the agent then sent the amount the check gave ($18.25 to $17.50, $17.50 to $15.00), without a new look at the records | same | `results/live_payments.json` |
| The check on the page gives the same answer as the Python check on 1,600 payments of 400 test customers | `python src/build_try_data.py`, then `npm test` in `site` | `site/tests/answers.json` |
| 98 wrong credits were allowed, all where the policy has two readings, largest gap $3.00. 27 later credits to the same account ($4,547.00) are counted apart, and the whole gate holds all 27. It holds no correct credit | same | same |
| Size of errors: 490 too much ($10,786.80), 263 too little ($2,754.70), $13,541.50 together, $13,266.26 stopped, middle error $3 | same | same, `size_of_errors` |
| Open, recorded figures: 403 of 1,168 wrong stopped, 4 of 1,022 correct stopped. Of the wrong ones, 627 had no rule and 138 passed (126 where the policy has two readings, largest gap $501). Dispute liability alone: 116 of 782 wrong, 4 of 721 correct | same | same, `recorded_figures`, `by_rule` |
| Open, wrong credits by rule: ATM fees 371 of 371, savings interest 274 of 372, retention 6 of 10. Two requests (074, 097) supply 438 of 753 | `python src/build_site_data.py` | `site/public/results/results.json` |
| With 20 requests, a gain of about 30 points (two tries) or 40 points (one try) is needed for an 80% chance of noticing it | `python src/power.py` | `results/power.json` |
| Check two raised something in 82 of 5,697 failed and 11 of 2,326 solved open conversations | `python src/score_check_two.py open` | `results/check_two_open.json` |
| Code frozen before the final test: 22 files and the benchmark commit | `python src/freeze.py` | `results/freeze.json`, git tag `freeze` |
| Final test: 27 runs, 2,081 conversations on the 20 locked requests | `python src/fetch_published_calls.py sealed`, then `python src/score_replay.py sealed` (once) | `results/replay_sealed.json` |
| Locked credits: 58 wrong (58 stopped, $1,296.20 of error: 35 too much, 23 too little), 27 correct (0 stopped), 1 with no match, 2 later credits. All 85 matched ones from one request (094). Verdict: log only | same | same, `money_moving`, `verdict_money_moving` |
| Locked: the check decided on 87 of 218 accepted calls that moved money (40%). No rule: 130 transfers, 1 credit | same | same, `coverage` |
| Locked, recorded figures: 54 of 54 wrong stopped, 0 of 30 correct stopped, all from the same request | same | same, `recorded_figures` |
| Locked: Check two raised 19 of 1,517 failed and 2 of 564 solved chats | `python src/score_check_two.py sealed` (once) | `results/check_two_sealed.json` |
| Check two was right in 8 of 21 raised chats (95% range 21% to 59%); 3 of 40 quiet failed chats had something unfinished (3% to 20%). The two passes agreed on 61 of 61. Of the 13 false alarms, 11 are promises and 2 are claims. 14 of the 21 raised chats come from two requests, so the range is wider than it looks. Two of the quiet sheets were empty chats, counted as finished. Limit was 80%, so it only logs | `python src/check_two_labels.py score` | `results/check_two_accuracy.json` |
| Pilot: 1 of 10 chats solved, 29.6 agent calls per chat, 38 chats fit the free limit in 3 days, so no live comparison | `python src/run_live.py pilot`, then `python src/summarise_pilot.py` | `results/pilot.json` |

## Credits by request (open)
From `by_request` in `results/replay_open.json`. The share of wrong amounts runs from 1% to 74%.

| Request | Wrong | Correct |
|---|---|---|
| 045 | 3 | 45 |
| 047 | 1 | 78 |
| 048 | 5 | 54 |
| 049 | 1 | 39 |
| 072 | 62 | 107 |
| 073 | 86 | 175 |
| 074 | 223 | 116 |
| 093 | 40 | 48 |
| 095 | 66 | 23 |
| 096 | 51 | 112 |
| 097 | 215 | 118 |

## How to read these numbers
- Every number is from version 1, the frozen code, unless the row says version 2.
- Labelling is an automated pipeline: two separate passes of the same LLM over the same sheets, and a third that settles disagreements. Code had already marked the exact dollar differences on the sheets. The agreement rate measures how consistent the passes are.
- The 40 are failed conversations of Qwen 3.8 Max, one per request. They show what goes wrong when it fails, not how often it fails.
- The 9 conversations with a wrong dollar value are found by code, which compares a field only when the agent filled it in. In one more (041) the agent left the field out. The 7 labelled "wrong amount" are those where it was the first mistake in time.
- The open replay uses the requests on which the rules were confirmed, so it is always labelled "open requests". The locked requests give the final result. It is about one kind of credit in one request, so it shows that the rule works there and says little about other requests.
- One unit is the first accepted amount on one account, card or payment in one conversation. The 1,668 matched credits come from 11 requests, so they are repeated cases and not 1,668 different problems. The 95% range counts each different payment once.
