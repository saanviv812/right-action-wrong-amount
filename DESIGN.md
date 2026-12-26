# Design

**Question the screen answers:** how much did the AI agent want to pay, how much should it be, and what happened?
**Reader:** someone who gives the page five seconds first, and one minute if it is clear.

## Directions tried

**A. The accounts sheet.** Two amounts one below the other, the chat on the left and the working on the right. This was built first. It needed too much reading before the idea was clear.

**B. The approval queue.** A list of payments waiting for release. It could belong to any refund or ticket tool.

**C. The cheque and the slip.** The AI agent's amount is on a cheque. The correct amount is on a paper slip, like the one from a bank's adding machine. A stamp says if the payment was stopped or paid.

**Choice: C.** The two amounts sit side by side in the same size, so they can be compared without reading. A cheque and a stamp already mean "payment" and "stopped". Other cases are cheque stubs with tear lines between them.

## Rules for this page
- One headline, two amounts and one stamp on the first screen. No opening paragraph.
- One line of explanation for each case.
- Sections in order: how it works, the result, how to launch it, what it is built with, more details.
- Plain words: "payment", "correct amount", "stopped". The benchmark is always named.
- Each section below has one point. Everything else opens on a click.
- Every number still comes from the results files.

## Principles taken from the references
Wise: one heavy headline with one money object. Revolut: one idea in each section. Ramp: a quiet screen with one accent. None of their colours, fonts or layouts are used.

## Tokens
| Token | Value | Use |
|---|---|---|
| `--page` | `#f1f5f2` | page |
| `--slip` | `#ffffff` | the slip and the stubs |
| `--cheque` | `#cfe5d8` | the cheque and the chosen stub |
| `--cheque-print` | `#5f9a80` | the fine printed pattern |
| `--ink` | `#14201c` | text |
| `--ink-2` | `#465650` | second text |
| `--wrong` | `#b3261e` | only for a wrong amount or a stopped payment |

All text has a contrast of at least 4.5:1. Red always comes with a word. There is one light theme, because paper is the idea.

- **Type:** Urbanist for headings and amounts, Figtree for text, tabular figures.
- **Corners:** 6px on the cheque and the stubs. The slip has straight sides and a torn edge. **Shadows:** none.
- **Pattern:** the loops on the cheque are drawn from one formula in `Rosette.tsx`.
- **Motion:** when a case opens, the slip comes out and then the stamp comes down. With reduced motion, the final state shows at once.

## States
Loading, a file that cannot be loaded, stopped, paid, missed, long replies, and a 360 px phone.
