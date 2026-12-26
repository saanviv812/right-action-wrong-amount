<h1 align="center">Right action, wrong amount</h1>

<p align="center">
  AI agents can pay bank customers the wrong amount.<br>
  This check calculates every amount again and stops the wrong ones before the money is sent.
</p>

<p align="center">
  <a href="#result">Result</a> &nbsp;|&nbsp;
  <a href="#how-it-works">How it works</a> &nbsp;|&nbsp;
  <a href="#built-with">Built with</a> &nbsp;|&nbsp;
  <a href="#run-it">Run it</a> &nbsp;|&nbsp;
  <a href="LAUNCH.md">Launch plan</a>
</p>

<p align="center">
  <a href="https://github.com/saanviv812/right-action-wrong-amount/actions/workflows/tests.yml"><img src="https://github.com/saanviv812/right-action-wrong-amount/actions/workflows/tests.yml/badge.svg" alt="Status of the tests"></a>
</p>

<p align="center">
  <img src="images/demo.gif" width="860" alt="Five payments from the project page. In the first, the AI agent wants to pay $203.40, the correct amount is $98.00, and the payment is stopped.">
</p>

In the first chat above, a customer said their savings interest was too low. The AI agent chose the correct action, a payment for the missing interest, but entered $203.40. The correct amount was $98.00.

## Result

<p align="center">
  <img src="images/result.png" width="860" alt="Wrong payments without the check: 753. With the check: 102. Correct payments stopped: 0 of 915.">
</p>

- The check stopped **651 of 753 wrong payments**. By value, that is $13,266.26 of $13,541.50 in errors (**98%**).
- It stopped **none of the 915 correct payments**.
- In a final test on requests that were kept aside, it stopped **58 of 58 wrong payments** and none of the 27 correct ones, all for one customer request.

The main test used 8,023 saved chats from [tau2-bench](https://github.com/sierra-research/tau2-bench), a public benchmark by Sierra for testing AI agents with simulated customers. The same requests were answered many times, so the 915 correct payments are 21 different ones. That puts the share of correct payments stopped between 0% and 16% (95% range).

<details>
<summary><b>Main test: all numbers</b></summary>
<br>

77 customer requests, answered by AI models in 27 published runs. The check was built using these requests.

| Payments by the AI agents | Count | Stopped |
|---|---:|---:|
| Wrong amount | 753 | 651 (86%) |
| Correct amount | 915 | 0 |
| Payment that is not in the benchmark's answer | 56 | 3 |

- **Wrong payments that were not stopped:** 102. In 98 of them, the bank's rule on a small bonus can be read in two ways, so the check allows both amounts. They differ by $3 or less. The other 4 have no rule in the check.
- **By type:** 371 of 371 for ATM fees, 274 of 372 for savings interest, 6 of 10 for card credits.
- **Size:** half of the errors are $3 or less. Two of the 11 requests with a wrong payment gave 438 of the 753.
- **Coverage:** the check could decide on 1,712 of the 2,501 times money moved (68%). Most of the others are card payments and transfers, where the customer chooses the amount.
- **Figures that are only recorded:** 403 of 1,168 wrong ones were stopped, and 4 of 1,022 correct ones.

</details>

<details>
<summary><b>Final test: all numbers</b></summary>
<br>

20 other requests were picked at random and kept aside. The code was locked first ([results/freeze.json](results/freeze.json)), then the test was run once.

| Payments by the AI agents | Count | Stopped |
|---|---:|---:|
| Wrong amount | 58 | 58 |
| Correct amount | 27 | 0 |
| Payment that is not in the benchmark's answer | 1 | 0 |

One of the 20 requests needed a payment that the check covers, so all 85 wrong and correct payments are for that request. The test plan asks for three such requests before the check stops payments on its own. Until then, it lists wrong payments and a person decides. The check could decide on 87 of the 218 times money moved in this test, and most of the others were transfers between accounts.

</details>

<details>
<summary><b>Other tests: why chats fail, what the agent says, live chats</b></summary>
<br>

- **Why chats fail.** 40 failed chats were sorted by their first mistake. In 7, the action was right and the amount was wrong. In 11, the action was right and another detail was wrong. In 15, the agent did something the answer does not have. In 7, a step was missed. An automated pipeline did the sorting: two separate passes of the same language model, which agreed on 38 of 40, and a third pass for the other two.
- **What the agent says.** A second check looks for replies that say something is done when the records do not show it. It was right in 8 of the 21 chats it raised in the final test. The plan asked for 80%, so it only keeps a record for now.
- **Live chats.** A pilot of 10 chats with a free model solved 1 request, which is under the limit in the plan for a larger live test.

</details>

Every number has the command that produced it in [EVIDENCE.md](EVIDENCE.md).

## How it works

```mermaid
flowchart LR
    C["Customer<br/>sends a message"] --> A["AI agent<br/>decides the payment"]
    A --> G{"Check calculates<br/>the amount again"}
    G -- "same amount" --> B["Money is sent"]
    G -- "different amount" --> S["Payment is stopped"]
    S -- "agent checks again" --> A
    S -- "after two stops" --> P["Bank employee<br/>decides"]

    classDef plain fill:#ffffff,stroke:#14201c,color:#14201c
    classDef check fill:#cfe5d8,stroke:#14201c,stroke-width:2px,color:#14201c
    classDef stop fill:#ffffff,stroke:#b3261e,stroke-width:2px,color:#b3261e
    class C,A,B,P plain
    class G check
    class S stop
```

1. **The customer sends a message.** For example, their savings interest is too low.
2. **The AI agent decides the payment.** It is a chatbot that runs on a language model. It reads the bank's rules and enters an amount.
3. **The check calculates the amount again.** This part is normal Python code, not AI. It uses the balance, interest rate and fees from the bank's records, and the bank's own rules.
4. **The two amounts are compared.** If they are the same, the money is sent. If they differ by even one cent, the payment is stopped and the agent is told why. After two stops, only a bank employee can approve it.

The check covers savings interest, ATM fee refunds and card credits. It also checks two figures that are only recorded: the interest difference in a report, and the most a customer can lose in a debit card dispute. If it has no rule for a payment, the payment goes through and is recorded as "not checked".

Payments are remembered by account. A stopped amount cannot be paid later under another name, and an account that got its correct payment does not get a second one in the same chat.

## Built with

| Tool | What it does here |
|---|---|
| **Python** | Calculates the correct amount, exact to the cent |
| **LangGraph** | Runs the AI agent step by step |
| **Model Context Protocol (MCP)** | Connects the AI agent to the bank's tools. The check sits here, so every payment passes through it |
| **FastAPI** | Lets another app send a payment and get back the check's answer |
| **React** | Shows the project page |

```
src/checks     the calculation for each type of payment
src/agent      the AI agent, and the step that stops a payment
src/api.py     the web service
tests          92 tests
results        the result files behind every number
site           the project page
```

## How the test was kept fair

- The 20 final requests were picked with a fixed random seed before the check was built.
- The pass marks were written before any chat was scored, and they never changed: [TEST_PLAN.md](TEST_PLAN.md).
- The code was locked before the final test, with a fingerprint of each locked file: [results/freeze.json](results/freeze.json).

## How it would launch in a bank

A bank has its own rules and records, so those come first. Then the staff approve every payment, with the check's amount shown next to the AI agent's amount. The check starts stopping payments only after it passes set limits on the bank's own payments. The stages, the limits and the number that switches it off are in [LAUNCH.md](LAUNCH.md).

## Run it

Python 3.12. The tests and the results need no API key.

```
git clone https://github.com/sierra-research/tau2-bench data/tau2-bench
git -C data/tau2-bench checkout 9daa383b5fe51615248e320759c86a9e100ba5fa
pip install -r requirements.lock.txt
pip install -e data/tau2-bench --no-deps
python -m pytest
```

<details>
<summary><b>Get the results again, or run the web service</b></summary>

```
python src/fetch_published_calls.py open      # download the saved chats
python src/score_replay.py open               # main test
python src/fetch_published_calls.py sealed    # chats for the final test
python src/score_replay.py sealed             # runs once: remove results/replay_sealed.json to repeat it
uvicorn api:app --app-dir src                 # the check as a web service, at /docs
```

The bank's rules do not say how a month of interest is counted. The check uses one twelfth of the yearly rate, which matches the interest already paid in the accounts.

</details>

On Windows, set `PYTHONUTF8=1` first and use a short folder path, because some package files have long names.

## Credits

Built by Saanvi Varma. Requests, bank rules and saved chats: [tau2-bench](https://github.com/sierra-research/tau2-bench) by Sierra Research (MIT licence) and the [tau-Knowledge paper](https://arxiv.org/abs/2603.04370). The bank in it, Rho-Bank, is simulated.

Related work: [DFAH-Bench](https://arxiv.org/abs/2607.20491) tests checks on the same banking requests, and [refund-guard](https://pypi.org/project/refund-guard/) sets refund limits in code. This project calculates the exact amount from the bank's rules and measures the size of each error.
