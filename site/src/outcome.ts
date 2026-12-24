import { dollars } from "./format";
import type { Case } from "./types";

export type Outcome = { held: boolean; mistake: boolean; short: string; stamp: string; detail: string };

/** What the check decided, and whether that was the right decision. */
export function outcomeOf(c: Case): Outcome {
  const right = c.correct.includes(c.agent);
  const correct = c.correct.map(dollars).join(" or ");
  if (c.decision === "hold" && !right) {
    return {
      held: true,
      mistake: false,
      short: "Held, amount was wrong",
      stamp: "Held before payment",
      detail: `The correct amount is ${correct}. The check would hold this credit and tell the agent why. In the published chat it was paid.`,
    };
  }
  if (c.decision === "hold") {
    return {
      held: true,
      mistake: true,
      short: "Wrongly held, figure was correct",
      stamp: "Held, and the figure was correct",
      detail:
        "The customer gave January 2026 as the day they noticed the payment. The rule counted more than 60 days and held the figure. The benchmark's answer is $500.00. This figure is only recorded, so no money moves.",
    };
  }
  if (right) {
    return { held: false, mistake: false, short: "Agrees", stamp: "Agrees, credit goes through", detail: "Both amounts match to the cent." };
  }
  return {
    held: false,
    mistake: true,
    short: "Missed, amount was wrong",
    stamp: "Let through",
    detail: `The benchmark's answer is ${correct}. The policy describes a small bonus in two ways, so the check accepts both results.`,
  };
}
