import { dollars } from "./format";
import type { Case } from "./types";

export type Outcome = { stopped: boolean; stamp: string; reason: string };

/** What the check decided for one saved payment. */
export function outcomeOf(c: Case): Outcome {
  if (c.decision === "hold") {
    const gap = Number(c.agent) - Number(c.correct[0]);
    return { stopped: true, stamp: "Stopped", reason: `${dollars(Math.abs(gap))} too ${gap > 0 ? "much" : "little"}` };
  }
  return { stopped: false, stamp: "Paid", reason: c.allowed.length > 1 ? "one of two allowed amounts" : "correct amount" };
}
