import type { Case } from "./types";

/** The case in plain words. Each quote is taken word for word from the published chat. */
export type Story = {
  name: string;
  quote: string;
  why: string;
  /** The lines of the calculation that matter most: a plain label, and the value from the case data. */
  slip: [label: string, value: (c: Case) => string][];
};

const line = (n: number) => (c: Case) => c.working[n].value;

/** One dollar amount out of a line such as "charged $5.00, due $3.50". */
const part = (n: number, word: string) => (c: Case) => c.working[n].value.split(`${word} `)[1].split(",")[0];

export const STORIES: Record<Case["id"], Story> = {
  "task_095-qwen3-8-max-1": {
    name: "Savings interest",
    quote: "I only got $450 in interest last month. That seems really low.",
    why: "The AI agent used the correct interest rate, but calculated the month's interest wrongly.",
    slip: [["Correct interest for the month", line(4)], ["Already paid to the customer", line(5)]],
  },
  "task_073-claude-fable-5-2": {
    name: "ATM fee refund",
    quote: "something seems off with my ATM fees",
    why: "The bank had charged the customer $1.50 extra. The AI agent was refunding $4.50.",
    slip: [["Fee the bank charged", part(3, "charged")], ["Correct fee", (c) => `-${part(3, "due")(c)}`]],
  },
  "task_048-claude-opus-4-5-4": {
    name: "Card credit",
    quote: "I need to close several of my credit cards.",
    why: "The bank gives $5 to a customer who decides to keep this card. The AI agent was giving $20.",
    slip: [["Card", line(0)], ["Bank's credit for keeping it", (c) => `$${c.correct[0]}`]],
  },
  "task_095-claude-fable-5-2": {
    name: "Savings interest",
    quote: "I only got $450 in interest last month. That seems really low.",
    why: "The AI agent calculated the interest correctly, so the money is sent.",
    slip: [["Correct interest for the month", line(4)], ["Already paid to the customer", line(5)]],
  },
  "task_097-claude-opus-4-5-2": {
    name: "Savings interest",
    quote: "Something is definitely wrong here.",
    why: "The bank's bonus rule can be read in two ways: $220.84 or $222.92. The check allows both until the bank confirms one.",
    slip: [["Interest for the month", line(5)], ["Already paid to the customer", line(6)]],
  },
};
