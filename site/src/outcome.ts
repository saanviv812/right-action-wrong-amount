import { dollars } from "./format";
import type { Case } from "./types";

export type Outcome = { held: boolean; wrong: boolean; short: string; stamp: string; reason: string };

/** What the check decided, and whether the agent's amount was wrong. */
export function outcomeOf(c: Case): Outcome {
  const wrong = !c.correct.includes(c.agent);
  const gap = Number(c.agent) - Number(c.correct[0]);
  const size = `${dollars(Math.abs(gap))} too ${gap > 0 ? "much" : "little"}`;
  if (c.decision === "hold") return { held: true, wrong, short: "Stopped", stamp: "Stopped", reason: size };
  if (wrong) return { held: false, wrong, short: "Paid, unclear rule", stamp: "Paid", reason: "bank to confirm" };
  return { held: false, wrong, short: "Correct, paid", stamp: "Paid", reason: "correct amount" };
}
