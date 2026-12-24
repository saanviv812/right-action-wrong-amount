# Design

**Question the screen answers:** did the agent get the amount right, and what happened when it did not?
**Reader:** an engineer or product manager who has one minute.

## Two directions

**A. The reconciliation sheet.** Bank staff compare two records of the same money, line by line, and mark the line that does not agree. The page is that sheet. The left side holds the conversation. The right side holds the working: balance, each part of the rate, interest due, interest already paid. The last line sets the agent's amount directly above the recalculated amount with the digits in the same columns. The digits that differ are marked, and the credit is held across the full width.

**B. The approval queue.** A list of credits waiting for release, like the screen a bank supervisor uses. Selecting one opens its details. The wrong ones sit in a "held" tray.

| Test | A | B |
|---|---|---|
| Does the first screen show the finding? | Yes, the two amounts are the largest thing on it | Only after a row is opened |
| Does the layout belong to this subject only? | Yes. It needs two amounts for one payment | A queue suits refunds, tickets or leave requests |
| Can the reader see why the amounts differ? | Yes, the working is on the sheet | Behind a click |
| Small phone | Conversation folds above the sheet | Table needs a second layout |
| Several cases | A plain list of cases under the sheet | Better than A |

**Choice: A**, with the list of cases taken from B in a simple form. The sheet explains the difference without a click, and the title could be hidden without the page losing its subject.

## Principles taken from the reference
Quiet screens with one accent for the one thing that matters. Thin rules instead of boxes and shadows. Normal text weight, with size and space doing the work. None of its colours, fonts or layouts are used.

## Tokens
| Token | Value | Use |
|---|---|---|
| `--paper` | `#f6f8f7` | page |
| `--sheet` | `#ffffff` | the sheet |
| `--ink` | `#14201c` | text (15.7:1 on paper) |
| `--ink-2` | `#4a5852` | second text (7.0:1) |
| `--rule` | `#cdd6d1` | lines between rows |
| `--held` | `#b3261e` | only for "does not agree, held" (6.5:1 on white) |
| `--held-wash` | `#fbe9e7` | behind differing digits |

One accent, red, with one meaning, and always with a word or a mark beside it. "Agrees" is black with a tick.
Dark mode is left out: a printed sheet is the idea, and one theme is tested fully.

- **Type:** Urbanist for headings and the two amounts. Figtree for text. Sizes 14, 16, 18, 22, 32, and the amounts from 44 to 88 by screen width. Tabular figures everywhere.
- **Space:** 4, 8, 12, 16, 24, 40, 64.
- **Corners:** 2px everywhere. **Shadows:** none.
- **Motion:** one sequence. When a case opens, the recalculated amount slides under the agent's amount, then the differing digits are marked. 200 ms each. With reduced motion the final state shows at once.

## States
Loading, a file that cannot be loaded, a case with no rule, a case the check got wrong, amounts from $0.38 to thousands, long replies, 360 px phone.
