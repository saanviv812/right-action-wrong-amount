# Test plan

Written on 24 December 2026, before any live run. The 20 sealed requests were not opened while building. Failed conversations from the open requests had already been labelled.

**What each part of the test can show**
1. **Offline replay of Check one (main evidence for the amount check, costs nothing).** Check one is run over money actions that published agents already made. Open requests are used while building. After the freeze it runs once over published conversations of the 20 sealed requests. Those are downloaded only then.
2. **Live comparison (main evidence for the whole system).** Baseline, prompt-only self-check and code checks, on the 20 sealed requests.

**What is reported first:** counts of wrong amounts stopped, correct actions wrongly stopped, and unfinished work caught, each by action and by request. Requests solved comes second.

**Registered comparison for requests solved:** the mean per-request difference in benchmark reward, code checks minus baseline, exact two-sided sign-flip test at 5%. Code checks minus self-check is reported with its interval and no pass or fail claim. This judges the whole system, never one rule. "Not significant" is written as "not shown", never as "no effect".

**Verdict on Check one, applied in this order to the sealed offline replay, for the check as a whole**
1. **Drop** if it stops fewer than half of the wrong amounts it covers, or if more than 10% of the correct covered actions are stopped.
2. **Log only, not enough evidence** if fewer than 10 different requests contain a covered action, or if the exact 95% upper limit for wrongly stopped correct actions is above 10%.
3. **Keep** otherwise.

No assumed cost figure takes part in the verdict.

**How a stop is judged right or wrong.** A separate scoring script, never imported by the agent or the checks, matches each amount with the reference action on tool and account, card or transaction. Same amount to the cent: correct. Different amount: wrong. No matching reference action: its own group, labelled by two independent automated labelling passes. The script is tested on open requests and is part of the freeze.

**What happens to an action**
- Amount agrees: it runs.
- Amount differs: it is held, and the agent sees the difference and the policy line. At most two holds per action, then a person takes over (this ends the chat).
- No rule covers it: in the test it runs and is logged as "not checked, a bank would send this to a person". In the benchmark a transfer ends the chat, so the checked arm would lose for that reason alone. The number of such actions is reported.
- Amounts with more than two decimals are held, never rounded silently.
- The number of extra customer turns, extra seconds, and cases where the agent said "done" before the action went through are all measured.

**How a held call is recorded.** The benchmark orchestrator is the only thing that runs a tool. A held call is saved with `error=True, execution_status="rejected"`, because scoring runs every other saved call again and would pay the held amount. A test must replay a held chat and compare the final records.

**What Check one can see.** A plain copy of account tables, the tool name, its arguments and the policy text already retrieved. Never the tools object or environment, because the benchmark stores a list made from the expected actions there. Test by name: `test_checks_cannot_see_answers`, which also changes the expected actions and confirms that every decision stays the same.

**Size of the live test, decided by quota and before any result.** A pilot of 5 open requests that contain a money action measures calls per chat, requests solved and money actions attempted. Chats possible = daily request limit x 3 days x 0.8 / measured calls per chat.

| Chats possible | Live test |
|---|---|
| 120 or more | 20 requests, 2 tries, 3 arms |
| 60 to 119 | 20 requests, 1 try, 3 arms |
| 40 to 59 | 20 requests, 1 try, baseline and code checks |
| Under 40 | No live comparison. The offline replay is the result, plus a few open requests shown as examples |

All of try 1 finishes for every arm before try 2 starts. Nobody looks at results in between. An incomplete try is dropped for all arms.

**Freeze.** A git tag and a SHA-256 list of the checks, prompts, scoring script, model name and settings, made before the first sealed run. Reruns only for a crash, a parsing fault or a harness fault, and then for every arm.

**Judges.** The benchmark's sentence judge uses a paid OpenAI model by default. Of the 77 open requests, 1 needs it. The runner sets a free judge in code and the page says so. Each chat is saved before it is scored.

**The 20 sealed requests are described as "20 random requests with four or more expected actions".** Published results show they are not harder than average: Qwen 3.8 Max solved 46 of 80 tries on them, 214 of 388 on all 97 requests, and 101 of 216 on the other requests with four or more actions. The list is not drawn again.
