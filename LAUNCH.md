# Launch document: amount check for a bank's support agent

A proposal for a bank whose AI agent can already pay small credits. The measured numbers come from tau2-bench, a public benchmark by Sierra with a simulated bank ([EVIDENCE.md](EVIDENCE.md)). The limits and stages are proposals.

## The problem
The agent often picks the right credit and enters the wrong amount. In 8,023 test chats it did so in 753 of 1,668 credits. 490 paid the customer too much and 263 paid too little. A customer who is paid too little may never notice.

## The decision
**Start by logging, with a person approving every credit.** The check works out each covered credit, and the person sees its answer beside the agent's amount. The check blocks nothing by itself yet, because the final test covered only one payment, and the plan asked for credits from three requests.

## What the agent may do

| Action | On day one | After blocking is switched on |
|---|---|---|
| Look up accounts and policy, answer questions | Agent alone | Agent alone |
| Savings interest, ATM fee refund, card retention credit | A person approves | Agent alone if the amounts agree, a person if they differ |
| Goodwill credits, card credits with another reason, disputes | A person approves | A person approves |
| A second credit in the same chat, or an account not in the records | A person | A person |
| Card payments and transfers | The customer confirms, within the bank's own limits | Same. The customer chooses the amount, so the check has nothing to compare |

Version 2 of the check (`src/v2`) follows this table for credits: one with no rule waits for a person, and after two stops every credit to that customer needs a person. The test results in this document are from version 1.

The check tests the amount. Whether a credit is due at all stays with the person: on the open requests, 68 credits worth $8,193.30 were not part of the correct solution, and the check stopped 3.

## Stages

| Stage | What happens | Move on when |
|---|---|---|
| 1. Log | The check records its decision. A person approves every credit and marks which amount was right | For each rule: at least 20 wrong and 20 correct credits reviewed, from 3 or more kinds of request. At least half of the wrong ones and at most 10% of the correct ones would have been held |
| 2. Hold with review | Differences wait for a person, who sees both amounts and the policy line | The same limits hold for four weeks, and people answer held credits within the time the bank promises its customers |
| 3. Hold and correct | The agent gets the reason and may try once more. After a second hold only a person can act | Stays under the switch-off number |

The limits in stage 1 are the ones written in the test plan before the final test. ATM fee refunds are the first candidate: the check held 371 of 371 wrong ones on the open requests. Savings interest needs the policy wording settled first (274 of 372).

## The number that switches it off
**If the check holds more than 10% of the correct credits in a week, blocking stops and the check goes back to logging.** This is the share of all correct credits that were held, as marked by the reviewers. A week needs at least 20 correct credits to be judged. The operations lead switches it off, credits that are waiting go to a person the same day, and every covered credit needs approval again.

Holding is also stopped at once if the policy for a covered credit changes, until the rule is updated and its test passes. The test compares each number in the code with the policy page.

## What is watched every week

| Measure | Test result on open requests | Why it matters |
|---|---|---|
| Correct credits held | 0 of 915, from 21 different payments | A customer waits for money that is due |
| Wrong credits held | 651 of 753 | The reason for having the check |
| Dollars of error that got through, on credits that were due | $275.24 of $13,541.50 | Size matters more than count |
| Dollars paid for credits that were not due | $8,133.30 of $8,193.30. Version 2 brings it to $750.00 | The check tests the amount, so a person decides if a credit is due |
| Calls that move money and have a rule | 1,712 of 2,501 | Shows what nobody is checking |
| Credits a reviewer sees per day, and minutes for each | Not measured. Stage 1 gives the first figure | Decides how many people are needed |
| Time a held credit waits, and what the customer is told | Not measured | The cost of a hold |

## Before a real start
- The policy team owns the rules, with a version and a date for each.
- One bonus in the policy is described in two ways. 98 wrong credits passed because of it, none more than $3 from the right amount. The bank should settle the wording first.
- Limits for one customer across several chats. The check remembers only the current chat.
- Records that cannot be edited: who proposed the amount, what the check worked out, who released it.
- Sign-in for the service, and the same check in front of every system that can pay a credit.

## What is not known yet
What an agent does after a hold was not measured, because the test used saved chats. Real customers, a real bank's way of counting interest, and other kinds of request are also open.

## Not part of this launch
A second check compares the agent's words with what it really did. It was right in 8 of the 21 locked chats it raised, below the 80% asked for in the plan. It stays as a log until it is improved and tested on new requests.
