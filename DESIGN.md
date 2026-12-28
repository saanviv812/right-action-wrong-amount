# Design

**Question the page answers:** what did the AI agent want to pay, what should it pay, and what happened?
**Reader:** someone who has never heard of the project and gives the page a few seconds first.

## The idea
The AI agent's amount is on a cheque. The amount my check calculates is on a torn paper slip, like the one from a bank's adding machine. A stamp says if the payment was stopped or paid. Two other ideas were tried before this: an accounts sheet, which needed too much reading, and an approval list, which could belong to any refund tool.

## The order of the story
1. Who is involved: a customer, a bank, and an AI agent, explained in one sentence.
2. One payment, from the customer's message to the stamp.
3. What happens after a payment is stopped.
4. The visitor tries to send a wrong payment.
5. What was tested, and the result.
6. Guardrails, cost, launch and tools. The long tables open on a click.

A word is explained before it is used. An example comes before the general rule.

## What was taken from the design files I read
- **Apple** (main one): one idea in each full-width section, a change of background colour in place of lines and boxes, centred headings, large type with weight 600, pill buttons, 18px corners, 80px between sections, and one shadow kept for the main object.
- **Wise:** one heavy amount next to one money object. **Revolut:** one point in each section.

The colours are my own, in bank greens. No logo, font or layout is copied.

## Tokens
All are in `site/src/tokens.css`.

| Token | Value | Use |
|---|---|---|
| `--white`, `--soft`, `--deep` | `#ffffff`, `#f3f6f4`, `#0d2b23` | section backgrounds |
| `--cheque` | `#cfe5d8` | the cheque and what the agent does |
| `--ink`, `--ink-2` | `#12211c`, `#465650` | text and second text |
| `--accent` | `#0b6b4f` | anything that can be pressed |
| `--wrong` | `#b3261e` | a wrong amount or a stopped payment |
| `--accent-on-deep`, `--wrong-on-deep` | `#7fd0b0`, `#f08b7f` | bars on the dark sections |

- **Type:** Urbanist for headings and amounts, Figtree for text, figures of equal width.
- **Motion:** the slip comes out, then the stamp comes down. With reduced motion, the final state shows at once.

## States
Loading, a file that did not load, stopped, paid, waiting for an employee, a wrong or empty amount, long chats, a 360px phone, and text at 200%.
