# Right action, wrong amount

A bank support agent can choose the correct action and still enter the wrong amount. In one published conversation, the agent found that a customer was owed interest and credited $203.40. The correct credit was $98.00.

This project builds a check that recalculates the amount in code before the money moves, and measures how often it helps and how often it wrongly stops a correct action.

**Status:** data and failure analysis are done. The amount check is being built. The agent and the live test come after it.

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

## How the data is kept fair
- 20 of the 97 requests were set aside with a fixed random seed, using only the number of expected actions. They are used once, at the end.
- The test plan and its pass marks were written before any test run: [TEST_PLAN.md](TEST_PLAN.md).
- Every number and the command behind it: [EVIDENCE.md](EVIDENCE.md).

## Run the tests
Python 3.12. No API key is needed.

```
pip install pytest==9.2.0
python -m pytest tests
```

## Credits
Requests, policies and published conversations: [tau2-bench](https://github.com/sierra-research/tau2-bench) by Sierra Research (MIT licence) and the [tau-Knowledge paper](https://arxiv.org/abs/2603.04370).

Checking an agent's action before it runs is an active research area. The closest work is [DFAH-Bench](https://arxiv.org/abs/2607.20491), which tests such checks on the same banking requests. This project adds a recalculation of the dollar amount and the size of each error.
