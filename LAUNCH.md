# Launch document: amount check for a bank's support agent

A proposal for a bank whose AI agent can already pay small credits. The measured numbers come from tau2-bench, a public benchmark by Sierra with a simulated bank ([EVIDENCE.md](EVIDENCE.md)). The limits and stages are proposals.

## The problem
The agent often picks the right credit and enters the wrong amount. In 8,023 test chats it did so in 753 of 1,668 credits. 490 paid the customer too much and 263 paid too little. A customer who is paid too little may never notice.

## The decision
**A bank employee approves every refund and credit at the start.** The check calculates each one it covers, and the employee sees that amount next to the AI agent's. The check does not stop payments by itself until it has done well on the bank's own payments. The final test covered one payment, and my test plan asks for payments from three requests.

## What the agent may do

| Action | At the start | After the check is switched on |
|---|---|---|
| Look up accounts and rules, answer questions | Agent alone | Agent alone |
| Savings interest, ATM fee refund, credit for keeping a card | An employee approves | Agent alone if the amounts are the same. If not, the payment is stopped and the agent tries again |
| Goodwill credits, other card credits | An employee approves | An employee approves |
| Any payment after two stops for one customer, or to an account not in the records | An employee approves | An employee approves |
| Card payments and transfers | The customer confirms, within the bank's own limits | Same. The customer chooses the amount |

Version 2 of the check (`src/v2`) already works like the last column for refunds and credits. The employee's screen and the sign-in are not built. They depend on the bank.

The check calculates the amount. Whether a payment should be made at all is for the employee: in the saved chats, 68 credits worth $8,193.30 should not have been made. Version 1 let $8,133.30 of this through, and version 2 let $750.00 through.

## Stages
Each type of payment moves on separately, so ATM fee refunds can be ahead of savings interest.

| Stage | What happens | Move on when |
|---|---|---|
| 1. Compare | An employee approves every credit and marks the correct amount. The check's answer is saved | At least 20 wrong and 36 correct payments have been reviewed. They are different payments, from 3 or more kinds of request. The check would have stopped at least half of the wrong ones and none of the correct ones |
| 2. Stop, with an employee | If the amounts differ, the payment waits for an employee, who sees both amounts and the bank's rule | Four weeks inside the limit below, and employees answer within the time the bank promises its customers |
| 3. Stop, and let the agent correct it | The agent is told why and can try again. After two stops, only an employee can approve | Three months inside the limit below |
| 4. The code fills in the amount | For a rule that has done well, the agent only chooses the action. The code enters the amount | This is the last stage |

Why 36: if none of 36 different correct payments is stopped, the real share of correct payments that get stopped is below 10%, with 97.5% confidence. Repeats of the same payment do not count, because they give the same answer again.

These limits are for a bank. The limits for my own test are in the [test plan](TEST_PLAN.md) and have not changed. ATM fee refunds would go first: version 1 stopped 371 of 371 wrong ones in the saved chats. For savings interest, the bank has to settle the wording of one bonus rule first (274 of 372).

## The number that switches it off
**If the check stops more than 10% of the correct payments in a week, it stops acting by itself, and an employee approves every payment again.** A week needs at least 20 correct payments to be judged. In a smaller week, one correct payment stopped is enough for a review. The operations lead switches it off, and payments that are waiting go to an employee the same day.

If a rule changes, the check stops acting on that payment type at once, until the code is updated and its tests pass. The tests compare each number in the code with the bank's rule page.

If a mistake is found in the check, the bank also has to look back. It runs the corrected rule on the earlier payments of that type, finds the other customers who were paid wrongly, and corrects them.

## What is watched every week

| Measure | Result on the saved chats | Why it matters |
|---|---|---|
| Correct payments stopped or waiting | Version 1: 0 of 915. Version 2: none stopped, 13 waiting. The 915 are repeats of 21 different payments | A customer waits for money that is due |
| Wrong payments stopped or waiting | Version 1: 651 of 753. Version 2: 658 of 753 | The reason for having the check |
| Wrong refunds and credits sent out | $21,734.80 with no check, $8,408.54 with version 1, $909.90 with version 2. In version 2 the check stopped $7,043.48 and $13,781.42 waits for an employee | Dollars matter more than the count |
| Times money moved and the check had a rule | 1,712 of 2,501 | Shows what nobody is checking |
| Payments an employee sees in a day, and minutes for each | Stage 1 gives the first figure | Decides how many employees are needed |
| Time a stopped payment waits, and what the customer is told | Stage 2 gives the first figure | The cost of a stop |
| Waiting payments that employees decide correctly | Stage 1 gives the first figure | $909.90 is reached only if they refuse the wrong ones |

## Before a real start
- The policy team owns the rules, with a version and a date for each.
- One bonus in the policy is described in two ways. 98 wrong amounts passed because of it, each within $3 of the right amount. The bank should settle the wording first.
- Limits for one customer across several chats. The check remembers only the current chat.
- Records that cannot be edited: who entered the amount, what the check calculated, who approved it.
- Sign-in for the service, and the same check in front of every system that can pay a credit.

## What is not known yet
In one live chat, two payments were stopped, and each time the agent then sent the amount the check gave it. If the rule itself were wrong, the agent would not notice, which is why the staff compare first. A bank would measure this on many more chats. Real customers, a real bank's way of counting interest, and other kinds of request are also open.

## Not part of this launch
A second check compares the agent's words with what it really did. It was right in 8 of the 21 locked chats it raised, below the 80% asked for in the plan. It only keeps a record until it is improved and tested on new requests.
