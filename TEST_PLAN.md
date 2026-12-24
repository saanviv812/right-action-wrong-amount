# Test plan

Version 5, 24 December 2026. Version 3 was written before the rules were run on any published conversation. Version 5 followed the last engineering review and the pilot. Version 4 followed the open replay and the engineering review, and changed five things: the gate remembers credits by account, amounts it cannot read are held, the 95% range counts each payment once, coverage is reported, and two limits without a formula are added (below). The verdict rule and its limits are the same. The 20 sealed requests were not opened while building.

**What Check one covers**

| Action | Dollar field | Rule | Policy documents | Moves money at once |
|---|---|---|---|---|
| Savings interest correction | `amount` | balance x correct yearly rate / 12, less the interest already posted | general 043, 045, 046 and each savings page | yes |
| Checking account fee refund | `amount` | fees charged, less rebates, less the fees the account page allows | general 017 and each checking page | yes |
| Retention credit on a credit card | `amount` | $5, $20 or $50 by card tier | logistics 003, cards 015 | yes |
| Interest discrepancy report | `amount_difference` | same as the first row | general 044 | no, it records a figure |
| Debit card dispute, unauthorised use only | `customer_max_liability_amount` | $50, $500 or unlimited, by days after the monthly statement | general 031 | no, it records a figure |

Two limits have no formula. A goodwill credit above $25 on a savings account is held, because general 043 says it needs a supervisor. A savings fee refund is held if it is more than the fees the account was charged.

Not covered: card payments, transfers, reward points, goodwill credits, credit card disputes and the disputed amount. The policy gives no formula for these, or the amount is the customer's choice. They are counted as "not checked".

Three readings of the policy are written down here because the documents leave room:
- The bank posts one twelfth of the yearly rate each month. The documents do not say so in words, but the interest already posted in the accounts follows it.
- On Silver and Silver Plus savings, a 0.025% relationship bonus is described loosely, so an amount with it and an amount without it are both accepted.
- A statement closes on the last day of the month. A customer cannot owe more than the payment itself, so the lower of the two figures is also accepted.

**What each part of the test can show**
1. **Open replay.** Check one is run over the covered actions in every published text-agent run that has banking conversations, on the open requests. The correct answers of these requests were used to confirm the rules, so this result is always labelled "open requests".
2. **Sealed replay (the main result for the amount check).** The same runs on the 20 sealed requests, downloaded and scored once, after the freeze.
3. **Live comparison (the main result for the whole system).** Baseline, prompt-only self-check and code checks.

**What is counted.** One unit is one amount that an agent put on one account, card or payment in one conversation, and that the bank's system accepted. If an agent repeats the same call, the first accepted one counts. Results are shown by unit and by request, because many units come from the same few requests. All runs are pooled for the verdict and also listed one by one. The number of different payments is printed beside every count, and the exact 95% range for wrongly stopped payments counts each different payment once, because the same payment returns in every run. Later credits to the same place, and amounts that cannot be read, are counted in groups of their own.

**What is reported first:** the share of money-moving calls the check can decide on, wrong amounts stopped, correct amounts wrongly stopped, and the dollars involved. Then the size and direction of the errors: too much or too little. Money actions with no matching correct action are always shown beside these, with their count and dollar total, because Check one is not built to stop them.

**Registered comparison for requests solved:** the mean per-request difference in benchmark reward, code checks minus baseline, exact two-sided sign-flip test at 5%. Code checks minus self-check is reported with its interval and no pass or fail claim. This judges the whole system, never one rule. "Not significant" is written as "not shown", never as "no effect".

**Verdict on Check one, applied in this order to the sealed replay**
1. **Log only, not enough evidence** if there are fewer than 20 wrong or 20 correct covered amounts, or if either group comes from fewer than 3 different requests.
2. **Drop** if it stops fewer than half of the wrong amounts, or stops more than 10% of the correct ones.
3. **Keep** otherwise.

If a group is empty, its rate is written as "none seen", never as 0% or 100%. The limits are product choices made in advance: a check that misses half of the wrong amounts does not save a reviewer any work, and holding more than one correct payment in ten would slow down too many customers. Money-moving actions and recorded figures are shown separately, and the verdict uses the money-moving ones.

**How a stop is judged right or wrong.** A separate scoring script, never imported by the agent or the checks, matches each amount with the correct action on tool and account, card or payment. Same amount to the cent: correct. Different amount: wrong. No matching correct action: its own group.

**What happens to an action**
- Amount agrees: it runs.
- Amount differs: it is held, and the agent sees the difference and the policy line. Credits are remembered for the account or card. A held amount is not paid under another label, and an account that already got a credit in the chat does not get a second one. The policy says this for checking accounts (general 017). For savings and cards it is a product choice, and these holds are counted separately. One exception: an amount the rules confirm can follow a credit they had no rule for. None of the 21 correct credits on open requests needs a second one. A credit to an account or card that is not in the bank's records is held. After two holds the gate locks credits to that account for the rest of the chat, and the agent is told to transfer the customer to a person. A hold does not count towards the benchmark's limit of ten tool errors.
- No rule covers it: in the test it runs and is logged as "not checked, a bank would send this to a person". In the benchmark a transfer ends the chat, so the checked arm would lose for that reason alone. The number of such actions is reported.
- Amounts with more than two decimals, and amounts that are not a readable number, are held.
- The replay judges the rule. It also sends each chat through the whole gate, in order, and prints both.
- The number of extra customer turns, extra seconds, and cases where the agent said "done" before the action went through are all measured.

**How a held call is recorded.** The benchmark orchestrator is the only thing that runs a tool. A held call is saved with `error=True, execution_status="rejected"`, because scoring runs every other saved call again and would pay the held amount. A test must replay a held chat and compare the final records.

If an agent sends several calls together, each is checked on its own, in order.

**Check two.** It compares what the agent said it did with the calls that went through. On the sealed requests, up to 40 chats that it raised and 40 failed chats that it did not raise are drawn with the fixed seed. Two separate labelling passes read them without knowing which were raised, and a third settles differences. Two figures are reported with 95% ranges: how many raised chats were right, and how many quiet chats had something unfinished. It stays as a reminder to the agent if at least 80% of the raised chats are right. Below that it is used for logging only.

**What Check one can see.** A plain copy of account tables, the tool name, its arguments and the fixed policy tables. Never the tools object or environment, because the benchmark stores a list made from the expected actions there. Test by name: `test_checks_cannot_see_answers`, which also changes the expected actions and confirms that every decision stays the same.

**Size of the live test, decided by quota and before any result.** A pilot of 5 open requests that contain a money action measures calls per chat, requests solved and money actions attempted. Chats possible = daily request limit x 3 days x 0.8 / measured calls per chat.

| Chats possible | Live test |
|---|---|
| 120 or more | 20 requests, 2 tries, 3 arms |
| 60 to 119 | 20 requests, 1 try, 3 arms |
| 40 to 59 | 20 requests, 1 try, baseline and code checks |
| Under 40 | No live comparison. The offline replay is the result, plus a few open requests shown as examples |

The comparison also needs a model that can solve some of these requests. It runs only if at least 2 of the 10 pilot chats are solved. With fewer, both versions would score close to zero and no difference could be seen. This line was added on 24 December after 7 of the 10 pilot chats, on open requests, and before the freeze.

If the free service slows the pilot down, the tokens-per-minute limit is measured too, and the smaller of the two sizes is used. All of try 1 finishes for every arm before try 2 starts. Nobody looks at results in between. An incomplete try is dropped for all arms.

**Freeze.** A git tag and a SHA-256 list of the checks, prompts, scoring script, model name and settings, made before the first sealed run. Reruns only for a crash, a parsing fault or a harness fault, and then for every arm.

**Judges.** The benchmark's sentence judge uses a paid OpenAI model by default. Of the 77 open requests, 1 needs it. The runner sets a free judge in code and the page says so. Each chat is saved before it is scored.

**The 20 sealed requests are described as "20 random requests with four or more expected actions".** Qwen 3.8 Max solved 46 of 80 tries on them, 214 of 388 on all 97 requests, and 101 of 216 on the other requests with four or more actions. The list is not drawn again.
