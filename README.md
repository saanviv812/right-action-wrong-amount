# Right action, wrong amount

A bank support agent can choose the correct action and still enter the wrong amount. In one published conversation, the agent found that a customer was owed interest and credited $203.40. The correct credit was $98.00.

This project builds a check that recalculates the amount in code before the money moves, and measures how often it helps and how often it wrongly stops a correct action.

**Result:** on 8,023 published chats, agents entered the wrong amount in 753 of 1,668 credits. The check stopped 651 of the 753 and none of the 915 correct ones. On 20 requests that were kept locked, it stopped all 58 wrong credits and none of the 27 correct ones, but they are all the same payment. The test plan asked for at least three requests, so the decision is **log first**: record what the check would hold and let a person review it.

## What goes wrong
An automated pipeline sorted 40 failed conversations from tau2-bench banking (model: Qwen 3.8 Max) by the first mistake that made each one fail.

| First mistake | Conversations (of 40) |
|---|---|
| An action the correct solution does not include | 15 |
| Right action, another wrong detail | 11 |
| Right action, wrong amount | 7 |
| Missed or unfinished step | 7 |

Two separate passes of the same LLM, each without seeing the other, agreed on 38 of 40 conversations (Cohen's kappa 0.93, where 1 is full agreement and 0 is chance). A third pass settled the other two.

Code found a wrong dollar value in at least 9 of the 40. In 3 of them the wrong amount was paid ($108.86 of error in total). In 3 others the agent moved money the correct solution does not move at all ($1,775 in total).

## What the check does
Before a credit goes through, code works out the amount again from the account records and the bank's policy pages. If the two differ by even one cent, the credit is held and the agent is told why. The gate remembers credits by account, so a held amount is not paid later under another label, and an account that got its correct credit does not get another in the same chat. Money never goes to an account or card that is not in the records. If no rule covers the action, the call goes through and is logged as "not checked". A bank would send those to a person.

```mermaid
flowchart LR
    C[Customer] --> T[Agent thinks]
    T -- wants to use a tool --> G{Amount check}
    G -- agrees or no rule --> B[(Bank records)]
    G -- differs: held, with the reason --> T
    B --> T
    T -- wants to reply --> K{Did the record change<br/>as the reply says?}
    K -- yes --> C
    K -- no: one reminder --> T
    G -- held twice --> P[Person at the bank]
```

The drawing shows the design with blocking switched on. The recommended first stage only logs. The agent is a two-step LangGraph graph: "think" and "compare the reply with the record". The bank's tools are served through the Model Context Protocol (MCP), and the amount check sits inside that server, so every tool call passes through it whatever agent is connected.

It covers savings interest corrections, ATM fee refunds and card retention credits. It also checks two figures that are only recorded and move no money: the interest difference in a report and the customer's liability in a debit card dispute.

The check tests the amount. It does not decide whether a credit is due. Where a rule exists, a bank could also let the code fill in the amount. The check is a first step that works with existing tools, and logging shows which rules are reliable enough for that.

The policy does not say how a month of interest is counted. The check uses one twelfth of the yearly rate, which matches the interest already posted in the accounts. A real bank would use its own method.

## Result on open requests
The check was run over 8,023 published conversations from 27 agent runs, on the 77 open requests. The rules were confirmed on these same requests, so the final test on the locked ones is reported separately below.

| Credits the agents paid | Count | Stopped by the check |
|---|---|---|
| Wrong amount | 753 | 651 (86%) |
| Correct amount | 915 | 0 |
| Credit the correct solution does not have ($3,934.62) | 56 | 3 |

The wrong credits add up to $13,541.50 of error, and the check stopped $13,266.26 of it. 490 paid the customer too much and 263 paid too little. Half of the errors are $3 or less, and two of the 11 requests supply 438 of the 753. The correct credits are 21 different payments that return in many runs. Counted that way, 0 of 21 were stopped, so the true rate could be as high as 16%.

The two recorded figures are counted apart: the check stopped 403 of 1,168 wrong ones and 4 of 1,022 correct ones. 627 of the wrong ones had no rule, and 138 passed, mostly where the policy has two readings. By rule, wrong credits stopped were 371 of 371 for ATM fees, 274 of 372 for savings interest and 6 of 10 for retention credits.

The check could decide on 1,712 of the 2,501 calls that moved money (68%). The rest are mostly card payments and transfers, where the customer chooses the amount.

Of the 102 wrong credits it did not stop, 98 are $3 or less from the correct amount. They depend on a small bonus that the policy describes in two ways, and the check accepts both. The other 4 had no rule.

## Final test on the locked requests
The code was frozen first, with a fingerprint of every file in [results/freeze.json](results/freeze.json). Then the 20 locked requests were opened and scored once, over 2,081 published conversations.

| Credits the agents paid | Count | Stopped by the check |
|---|---|---|
| Wrong amount | 58 | 58 |
| Correct amount | 27 | 0 |
| Credit the correct solution does not have ($140.00) | 1 | 0 |

The 58 wrong credits add up to $1,296.20 of error. All 85 wrong and correct credits are the same payment, a savings interest correction, entered by different agents. One payment cannot give a useful error rate: the 95% range for correct credits stopped is 0% to 98%. It is also close to open request 095, with the same account type, balance and rate. The plan's rule needs at least three requests with wrong and three with correct credits, so the verdict is "log only, not enough evidence". The check could decide on 87 of the 218 calls that moved money (40%). 130 of the others are transfers between accounts.

**What this means for a bank:** the locked test covers one payment, so it cannot support blocking. The next step is logging until the check has seen at least 20 wrong and 20 correct credits, each from three or more kinds of request. [LAUNCH.md](LAUNCH.md) has the stages and the number that switches it off.

**The reply check:** a second check compares what the agent says it did with the calls that went through. On the locked requests it raised 21 of 2,081 chats, and in 8 of the 21 the agent had said something was done, or would be, before the records showed it (95% range 21% to 59%). In a sample of 40 failed chats that it did not raise, 3 had something unfinished. The plan asked for 80%, so this check is used for logging only. 11 of the 13 false alarms are about promises, so a next version should judge a promise only when the chat has really ended. The chats were labelled by an automated pipeline: two separate passes of the same LLM, without knowing which chats were raised. They agreed on all 61.

**Live chats:** a pilot of 10 chats with a free model solved 1 request. The plan's size rule allows a live comparison only when at least 40 chats fit the free limit and at least 2 pilot chats are solved. 38 fit, so there is no live comparison of requests solved.

## How the data is kept fair
- 20 of the 74 requests with four or more expected actions were set aside with a fixed random seed. They are used once, at the end.
- The pass marks for the amount check were written before any published chat was replayed, and they never changed. Other parts of the plan were updated after the open replay and during the pilot, and all of it was frozen before the locked requests were opened: [TEST_PLAN.md](TEST_PLAN.md).
- Every number and the command behind it: [EVIDENCE.md](EVIDENCE.md).

## Run it
Python 3.12. No API key is needed for the tests or the replay.

```
git clone https://github.com/sierra-research/tau2-bench data/tau2-bench
git -C data/tau2-bench checkout 9daa383b5fe51615248e320759c86a9e100ba5fa
pip install -r requirements.lock.txt
pip install -e data/tau2-bench --no-deps

python -m pytest                              # tests
python src/fetch_published_calls.py open      # download the published conversations
python src/score_replay.py open               # the first table above
python src/fetch_published_calls.py sealed    # the locked requests
python src/score_replay.py sealed             # runs once: remove results/replay_sealed.json to repeat it
uvicorn api:app --app-dir src                 # the check as a web service, at /docs
```

On Windows, set `PYTHONUTF8=1` first and use a short folder path, because some package files have long names.

## Credits
Requests, policies and published conversations: [tau2-bench](https://github.com/sierra-research/tau2-bench) by Sierra Research (MIT licence) and the [tau-Knowledge paper](https://arxiv.org/abs/2603.04370).

Checking an agent's action before it runs is an active research area. The closest work is [DFAH-Bench](https://arxiv.org/abs/2607.20491), which tests such checks on the same banking requests. [refund-guard](https://pypi.org/project/refund-guard/) enforces refund caps and time windows in code. This project adds a recalculation of the dollar amount from the bank's policy, and the size of each error.
