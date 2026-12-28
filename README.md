# Right action, wrong amount

[![Status of the tests](https://github.com/saanviv812/right-action-wrong-amount/actions/workflows/tests.yml/badge.svg)](https://github.com/saanviv812/right-action-wrong-amount/actions/workflows/tests.yml)

A bank customer writes in to say their savings interest is too low. The bank's AI agent agrees and pays them $203.40. The correct amount was $98.

I built a check that calculates the amount again before the money is sent, and stops the payment if it is wrong.

<img src="images/demo.gif" width="860" alt="Five payments from the project page. In the first, the AI agent wants to pay $203.40, the correct amount is $98.00, and the payment is stopped.">

## Does it work?

I ran it on 8,023 saved chats from [tau2-bench](https://github.com/sierra-research/tau2-bench), a public benchmark by Sierra where AI agents handle requests from simulated bank customers. The agents entered 753 wrong amounts, which came from 11 customer requests, and two of those requests gave 438 of them. The check stopped 651 of the 753 and none of the 915 correct payments.

The wrong amounts were off by $13,541.50, and the check stopped 98% of that ($13,266.26). One request gave 74% of this money. The agents also made 68 payments, worth $8,193.30, that the benchmark does not expect at all. The check tests the amount and not whether a payment is due, so it stopped 3 of those. Counting them too, it stopped 61% of the wrong money. My second version holds back 95.8%.

These numbers come from the check alone, run over the saved chats. They belong to version 1, which I locked before the final test.

<img src="images/result.png" width="860" alt="Wrong payments without the check: 753. With the check: 102. Correct payments stopped: 0 of 915.">

Of the 102 it let through, 98 are because one bonus rule of the bank can be read in two ways. The check allows both amounts, and they differ by $3 or less. The other 4 are card credits it has no rule for.

The same requests were answered many times by different AI models, so those 915 correct payments are repeats of 21 different ones. I used these requests while building the check, so the final test uses requests I had kept aside.

I picked those 20 requests at random, from the 74 that need four or more steps, and kept them aside. I ran them only once, after locking the code. One of them needed a payment the check covers. It stopped all 58 wrong payments for that request and none of the 27 correct ones. My test plan asks for three such requests before the check stops payments on its own. Until then, it lists wrong payments for a person to decide.

<details>
<summary>Numbers from both tests</summary>

First test, 77 customer requests, 27 published runs. In a run, one AI model answers all the requests, several times. I built the check using these requests.

| Payments by the AI agents | Count | Stopped |
|---|---:|---:|
| Wrong amount | 753 | 651 (86%) |
| Correct amount | 915 | 0 |
| Payment the benchmark does not expect | 68 | 3 |

The check stopped 371 of 371 wrong ATM fee refunds, 274 of 372 wrong interest payments and 6 of 10 wrong card credits. Half of the errors are $3 or less. It had a rule for 1,712 of the 2,501 times money moved (68%). Most of the others are card payments and transfers, where the customer chooses the amount.

It also checks two figures that are only written in the records: the interest difference in a report, and the most a customer can lose in a debit card dispute. These are not payments. It flagged 403 of 1,168 wrong figures and 4 of 1,022 correct ones.

Final test, 20 requests kept aside.

| Payments by the AI agents | Count | Stopped |
|---|---:|---:|
| Wrong amount | 58 | 58 |
| Correct amount | 27 | 0 |
| Payment the benchmark does not expect | 1 | 0 |

All 85 wrong and correct payments here are for the same request. The check had a rule for 87 of the 218 times money moved. Most of the others were transfers between accounts.

</details>

<details>
<summary>Other things I tried</summary>

Before building, I looked at why the agents fail. An automated pipeline sorted 40 failed chats by their first mistake: 7 had the right action with the wrong amount, 11 had another detail wrong, 15 did something that was not needed, and 7 missed a step. Two separate passes of the same language model agreed on 38 of 40, and a third pass settled the other two.

I also wrote a second check, for replies where the agent says something is done but the records do not show it. It was right in 8 of the 21 chats it raised in the final test. I had set 80% as the pass mark, so it only keeps a record for now.

I ran my own agent, built with LangGraph and MCP, in 10 live chats with a free model, 5 with the checks and 5 without. It solved 1. The free limit had room for 38 chats in all, and my plan needed at least 40, so I did not run a bigger live test.

</details>

Every number here has the command that produced it in [EVIDENCE.md](EVIDENCE.md).

## How it works

<img src="images/flow.svg" width="620" alt="The customer sends a message. The AI agent decides the payment. The check calculates the amount again. Same amount: the money is sent. Different amount: the payment is stopped and the agent checks again. After two stops, a bank employee takes over.">

The agent is a chatbot that runs on a language model. It reads the bank's rules and decides what to pay. The check is normal Python code. It takes the balance, interest rate and fees from the bank's records and calculates the payment using the same rules. Even a one cent difference stops the payment.

It covers savings interest, ATM fee refunds and the credit for keeping a card. The check sits inside the server that gives the agent its bank tools, so the agent cannot make a payment the check covers without passing it. In version 1, payments with no rule still go through and are recorded as "not checked", and a stop is remembered for that one account.

After the final test I wrote version 2, in `src/v2`. A refund or credit with no rule now waits for a bank employee to approve it. Stops are remembered for the customer, so a stopped amount can go to another of their accounts only if the bank's rules give that amount there, or an employee approves it. After two stops, every refund or credit to that customer needs an employee. Card payments and transfers, where the customer chooses the amount, still go through. Version 2 also uses the state or country in the record to decide if an ATM is abroad.

On the same saved chats, version 2 held back 95.8% of the wrong money, against 61% for version 1. That includes payments that were not due. It held back 658 of the 753 wrong amounts, and also 13 of the 915 correct ones, all after two stops for the same customer. I have not used version 2 in live chats or in the final test.

The agent is built with LangGraph, and the bank's tools are connected through the Model Context Protocol (MCP). There is a small FastAPI service, so another app can send a payment and get the check's answer. The page is in React.

For version 1, the calculations are in `src/checks`, and the agent and the step that stops payments are in `src/agent`.

## Using it in a real bank

A bank has its own rules and records, so those have to be added first. After that, I would let the staff approve every interest payment, refund and card credit, with the check's amount shown beside the agent's. It should stop payments on its own only after it does well on the bank's own payments. The limits I would use are in the [launch plan](LAUNCH.md).

## Run it

You need Python 3.12 on Windows or Linux. The tests run on Windows and Linux after every push. The check is normal code and the chats are already saved, so the tests and the results run without an API key. Only live chats need one, because an AI model has to reply. For those, copy `.env.example` to `.env` and add a Gemini key.

```
git clone https://github.com/saanviv812/right-action-wrong-amount
cd right-action-wrong-amount
git clone https://github.com/sierra-research/tau2-bench data/tau2-bench
git -C data/tau2-bench checkout 9daa383b5fe51615248e320759c86a9e100ba5fa
python -m venv .venv
source .venv/bin/activate                      # on Windows: .venv\Scripts\activate
pip install -r requirements.txt
pip install -e data/tau2-bench --no-deps
python -m pytest
```

To get the results again:

```
python src/fetch_published_calls.py open      # download the saved chats
python src/score_replay.py open               # first test
python src/score_v2.py                        # version 2 on the same chats
python src/fetch_published_calls.py sealed    # chats for the final test
python src/score_replay.py sealed             # runs once: remove results/replay_sealed.json to repeat it
```

To start the web service, run `uvicorn api:app --app-dir src` and open `/docs`. To open the page on your computer, run `npm ci` and `npm run dev` in the `site` folder. On Windows, set `PYTHONUTF8=1` first and keep the folder path short. `requirements.txt` has the same versions as `requirements.lock.txt`, the Windows file I locked before the final test.

The [test plan](TEST_PLAN.md) has the pass marks. I set the ones for the amount check before running it on any chat, and the 80% for the second check before the final test. The bank's rules say that interest is added daily. I used one twelfth of the yearly rate for a month, because it matches the interest already paid in the accounts and the benchmark's own answers.

## Credits

The customer requests, bank rules and saved chats come from [tau2-bench](https://github.com/sierra-research/tau2-bench) by Sierra Research (MIT licence). Their [paper](https://arxiv.org/abs/2603.04370) explains how the banking part was made.

Two other projects work on a similar problem. [DFAH-Bench](https://arxiv.org/abs/2607.20491) compares different ways of checking an AI agent's actions, using the same banking requests. [refund-guard](https://pypi.org/project/refund-guard/) is a Python package that blocks refunds that are above a set limit or too late. My check calculates the exact amount from the bank's rules.

The code in this project is under the [MIT licence](LICENSE).

Saanvi Varma
