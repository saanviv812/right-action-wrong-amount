import { dollars } from "./format";
import type { Case } from "./types";

export type Outcome = { held: boolean; short: string; stamp: string; detail: string };

/** What the check decided, and whether that was the right decision. */
export function outcomeOf(c: Case): Outcome {
  const right = c.correct.includes(c.agent);
  const correct = c.correct.map(dollars).join(" or ");
  if (c.decision === "hold" && !right) {
    return {
      held: true,
      short: "Held, amount was wrong",
      stamp: "Held before payment",
      detail: `The correct amount is ${correct}. In the published chat the agent's amount was paid. With the check, no money moves and the agent is told why.`,
    };
  }
  if (c.decision === "hold") {
    return {
      held: true,
      short: "Held, figure was correct",
      stamp: "Held, and the figure was correct",
      detail:
        "The agent typed January 2026 as the day the customer noticed the payment. The rule used that date and counted more than 60 days, so it held a correct figure.",
    };
  }
  if (right) {
    return { held: false, short: "Agrees", stamp: "Agrees, credit goes through", detail: "Both amounts match to the cent." };
  }
  return {
    held: false,
    short: "Let through, amount was wrong",
    stamp: "Let through",
    detail: `The benchmark's answer is ${correct}. The policy describes a small bonus in two ways, so the check accepts both results.`,
  };
}
