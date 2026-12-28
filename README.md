# Right action, wrong amount

[![Status of the tests](https://github.com/saanviv812/right-action-wrong-amount/actions/workflows/tests.yml/badge.svg)](https://github.com/saanviv812/right-action-wrong-amount/actions/workflows/tests.yml)

A bank customer writes to the bank's chatbot: "I only got $450 in interest last month. That seems really low."

The customer is right. The bank owes them $98 more. But this chatbot is an AI agent, which means it can also send money, and it tries to pay $203.40.

It chose the right action and entered the wrong amount. I built a check that calculates the amount again before any money is sent, and stops the payment if it is different.

[![The customer's message, the $203.40 the AI agent wants to pay, the $98.00 my check calculates, and a stamp that says stopped. Four more payments follow.](images/demo.gif)](https://saanviv812.github.io/right-action-wrong-amount/)

[Try to get a wrong payment past the check](https://saanviv812.github.io/right-action-wrong-amount/). It runs in the browser, with no sign-in.

## Why this, and why now

I found the problem in saved chats. The paper behind a public benchmark for bank support says that AI agents struggle "to reason accurately over complex internal policies" ([τ-Knowledge](https://arxiv.org/abs/2603.04370)). I read some of its failed chats to see what that looks like, and one of them was the customer above.

It matters more now because companies are starting to let AI agents send money. J.P. Morgan Payments [wrote in September 2026](https://www.jpmorgan.com/payments/newsroom/ai-agent-controls-payments): "When agents can move money, authority cannot remain in the prompt." Others have built checks for what an agent is allowed to do, and I name them [below](#credits). Mine asks a smaller question: is this the exact amount the bank's own rules give? It also counts each mistake in dollars.

## The first version

I started with [tau2-bench](https://github.com/sierra-research/tau2-bench), a public benchmark by Sierra. It has a simulated bank, simulated customers and thousands of saved chats with different AI models. It also has the correct answer for each request, so I could see when an AI agent paid a wrong amount.

A language model writes one word after another, and it can get a sum wrong even when it has read the right rule. So I did not ask another AI model to check the amount. I wrote the bank's rules for savings interest, ATM fee refunds and card credits in normal Python code. The code reads the balance, the rate and the fees from the bank's records and does the sum itself.

I ran it on 8,023 saved chats. The AI agents had entered 753 wrong amounts. My check stopped 651 of them, and none of the 915 correct payments. In money, it stopped 98% of the error in those amounts.

## What I had missed

The 98% looked very good, so I asked what it was a percentage of. It counted only the payments that were due but had a wrong amount. The AI agents had also made 68 payments, worth $8,193.30, that should not have been made at all. My check looked at the amount and not at whether the payment was due, so 65 of them went through.

When I counted these too, the first version had stopped 61% of the wrong money.

## The second version

I made two changes. If the bank's rules have no fixed amount for a refund or credit, the payment now waits for a bank employee. And stops are now remembered for the customer. Earlier they were remembered for one account, so an AI agent that was stopped on one account could try the same amount on another.

On the same chats, the wrong refunds and credits that go out fell from $21,734.80 without my check, to $8,408.54 with the first version, to $909.90 with the second. That is 95.8% held back. The check stopped $7,043.48 of it by itself, and $13,781.42 waits until an employee decides.

<img src="images/result.png" width="560" alt="Wrong refunds and credits: $21,734.80 without my check, $8,408.54 with the first version, $909.90 with the second version.">

No correct payment was refused. 13 of the 915 had to wait for an employee, all after two stops for the same customer. These are the 77 customer requests I used while building.

Before building, I had also kept 20 customer requests aside. I ran the first version on them one time, after locking its code. One of them needed a payment that the check covers. It stopped all 58 wrong payments for that request and none of the 27 correct ones. My plan asked for three such requests before the check may stop payments by itself, so in a bank the staff would approve first.

What I learnt from this project is to ask "percentage of what?" before I believe a good number, mainly when it is my own.

## How it works

<img src="images/flow.svg" width="560" alt="A customer says their interest is too low. The AI agent wants to pay $203.40. My check calculates $98.00 from the bank's records. If the amounts are the same, the money is sent. If they are different, the payment is stopped, and the AI agent is told why and tries again. After two stops, or if the bank has no fixed amount, an employee decides, and the payment can be saved as a new test for the check.">

The AI agent and the check are separate. The agent runs on a language model and decides what to pay. The check is code, and it sits inside the server that gives the agent its bank tools, so the agent cannot send a refund or credit without passing it.

I built the agent with LangGraph, which runs it step by step, and connected the bank's tools through MCP (Model Context Protocol), a standard way to give tools to an AI model. A small FastAPI service lets another app send a payment and get the check's answer.

The first version is in `src/checks` and `src/agent`. The second is in `src/v2`.

## Guardrails and feedback loops

A guardrail stops a bad result before it reaches a person. Here it is the check and the bank employee behind it. In the saved chats, the second version stopped 505 payments and sent 219 to an employee. The code is in [`src/v2/gate.py`](src/v2/gate.py). It covers refunds and credits. For card payments and transfers the customer chooses the amount, so there is nothing to calculate, and these go through.

A feedback loop uses a mistake to make the next result better. There are two:

- During the chat, the agent is told why its payment was stopped and what the correct amount is, and tries again. In one of my live chats, the agent entered $18.25, was stopped, and then sent the correct $17.50. The same happened with a second payment in that chat.
- After the chat, a stopped payment is saved with the bank records it needs. One command adds the correct answer and turns it into a test. This is in [`src/v2/feedback.py`](src/v2/feedback.py).

## Speed, cost and tests

**1.5 milliseconds to check a payment, with no model cost.** A second AI model could have checked the first one, but it would add a cost and a wait to every payment, and it can get a sum wrong too. The bank's rules are fixed, so I used code. I timed it on 1,754 payments, with the bank's records already loaded, and 95% were checked within 5.2 milliseconds.

**11.2 cents of model cost for one chat with my AI agent.** At every step the agent reads the bank's rules and the whole chat again, and each reading is charged. Only the end of this text is new, so the model service reuses the rest at a tenth of the price. This is called prompt caching, and it covered 76% of the text. At the full price a chat would cost 34.5 cents. For 1,000 such chats, that is $112 and not $345.

**309 payments that were held back are now tests.** Each one is saved with its bank records and the correct answer. They all run again after every change in the code, through the check and through the whole second version, so if I break a rule, I know before it is used.

The cost is the average of 10 live chats, which cost 1.5 to 46.2 cents each. It is worked out from the text the model read, at the public price of Gemini 3.5 Flash-Lite. I used the free plan. I measured the speed on my laptop.

## Use it with your own AI agent

Any company whose AI agent gives refunds or credits can use the check with its own rules, for example a bank, a payments app or a shop. It is one file, [`src/payment_check.py`](src/payment_check.py), and needs no other package.

```
pip install git+https://github.com/saanviv812/right-action-wrong-amount
```

You write a function that gives the correct amount from your own records:

```python
from payment_check import PaymentCheck

def refund_due(payment):
    order = ORDERS[payment["order_id"]]
    return order["price"] - order["used_coupon"]

check = PaymentCheck(rules={"refund": refund_due}, send=send_money,
                     customer=owner_of_order, pays_to="order_id")

answer = check.pay("refund", {"order_id": "A17", "amount": "900"})
# answer.status: stopped
# answer.reason: The rule gives 750, not 900. No money was sent.
```

Let the agent call `check.pay` and not your payment system. Give `answer.reason` back to the agent so it can try again. If the function returns `None`, or after two stops for one customer, the payment waits until a person calls `check.approve` or `check.reject`. An order that already got a payment is not paid again unless that person says so.

The full example, a shop with sample orders, is in [`examples/shop_refund.py`](examples/shop_refund.py). The code that counts stops is the same one my bank check uses. The numbers above are for the bank's rules, so a company would first test its own rule on its own past payments. If a customer can return items one by one, use the return number in place of the order number. The check remembers stops in memory, so a service with many servers would keep them in a database.

## More about the tests

<details>
<summary>What the numbers cover</summary>

"Wrong money" is what was paid too much or too little, plus payments that should not have been made. It covers refunds and credits. Card payments and transfers are not counted, because the customer chooses the amount.

The chats are for 77 customer requests, each answered many times by different AI models. The agents gave a refund or credit in 870 of the 8,023 chats. The 753 wrong amounts came from 11 requests, and the 915 correct payments are repeats of 21 different ones. I built the check using these requests.

One request gave 74% of the error in wrong amounts. Without that request, the first version holds back 29% of the wrong money and the second holds back 93%. One single chat gave $6,126.97 of payments that should not have been made. Without that chat, it is 85% and 94%, and without both, 61% and 86%.

The first version stopped 371 of 371 wrong ATM fee refunds, 274 of 372 wrong interest payments and 6 of 10 wrong card credits. For 98 of the payments it let through, one bonus rule of the bank can be read in two ways. The check allows both amounts, and they differ by $3 or less. It had a rule for 1,712 of the 2,501 times money moved. Most of the others are card payments and transfers.

The second version ran on the 77 requests. The final test on the 20 requests kept aside was with the first version, and all 85 payments in it are for the same request.

</details>

<details>
<summary>Other things I tried</summary>

Before building, I looked at 40 failed chats of one model, Qwen 3.8 Max, and sorted them by their first mistake. 7 had the right action with the wrong amount, 11 had another detail wrong, 15 did something that was not needed, and 7 missed a step. The sorting was done by AI models in two separate passes, which agreed on 38 of 40. A third pass settled the other two.

I also wrote a second check, for replies where the agent says something is done but the records do not show it. It was right in 8 of the 21 chats it raised in the final test. I had set 80% as the pass mark, so it only keeps a record for now.

My own agent ran in 10 live chats with a free model, 5 with the check and 5 without, and solved 1. The free limit had room for 38 chats, and my plan needed at least 40, so I did not run a bigger live test.

</details>

Every number here has the command that produced it in [EVIDENCE.md](EVIDENCE.md). The pass marks are in the [test plan](TEST_PLAN.md), written before the final test.

## Using it in a real bank

A real bank has its own rules and records, so I would add those first. In the beginning, the staff would approve every refund and credit, and see the check's amount next to the agent's. The check would start stopping payments by itself only after it does well on the bank's own payments. The [launch plan](LAUNCH.md) has the stages and the limits.

## Run it

You need Python 3.12 on Windows or Linux. The tests and the results do not need an API key, because the check is normal code and the chats are already saved.

```
git clone https://github.com/saanviv812/right-action-wrong-amount
cd right-action-wrong-amount
git clone https://github.com/sierra-research/tau2-bench data/tau2-bench
git -C data/tau2-bench checkout 9daa383b5fe51615248e320759c86a9e100ba5fa
python -m venv .venv
source .venv/bin/activate                      # on Windows: .venv\Scripts\activate
pip install -r requirements.txt
pip install -e data/tau2-bench --no-deps
pip install --no-deps .                        # the check as a package, for the shop example
python -m pytest
python examples/shop_refund.py
```

The benchmark needs LiteLLM 1.82.6, an older version with known security notices, so use this setup only to repeat my tests. The check itself does not install it.

To get the results again:

```
python src/fetch_published_calls.py open      # download the saved chats
python src/score_replay.py open               # first version
python src/score_v2.py                        # second version, on the same chats
python src/fetch_published_calls.py sealed    # chats for the final test
python src/score_replay.py sealed             # runs once: remove results/replay_sealed.json to repeat it
```

To open the page on your computer, run `npm ci` and `npm run dev` in the `site` folder. To start the web service, run `uvicorn api:app --app-dir src` and open `/docs`. For live chats, copy `.env.example` to `.env` and add a Gemini key. On Windows, set `PYTHONUTF8=1` first and keep the folder path short.

The bank's rules say that interest is added daily. I used one twelfth of the yearly rate for a month, because it matches the interest already paid in the accounts and the benchmark's own answers.

## Credits

The customer requests, bank rules and saved chats come from [tau2-bench](https://github.com/sierra-research/tau2-bench) by Sierra Research (MIT licence). Their [paper](https://arxiv.org/abs/2603.04370) explains how the banking part was made.

Checking an AI agent's action before it runs is an active research area, and I learnt from this work: [Reason Less, Verify More](https://arxiv.org/abs/2607.07405), [LedgerAgent](https://arxiv.org/abs/2606.20529), [JevAct](https://arxiv.org/abs/2610.38620), [NOMOS](https://arxiv.org/abs/2610.11030), [Solver-Aided Verification](https://arxiv.org/abs/2603.20449), [SABER](https://arxiv.org/abs/2512.07850), [DFAH-Bench](https://arxiv.org/abs/2607.20491), which uses the same banking requests, [BankGateBench](https://arxiv.org/abs/2612.04538) and [refund-guard](https://pypi.org/project/refund-guard/). My project applies the idea to the exact amount of a bank payment and measures the error in dollars.

The code in this project is under the [MIT licence](LICENSE).

Saanvi Varma
