import type { Case } from "./types";

/** The case in plain words. Each quote is taken word for word from the published chat. */
export type Story = {
  name: string;
  quote: string;
  why: string;
  /** The lines of the sum that matter most: a plain label, and which line of the full working it shows. */
  slip: [label: string, line: number][];
};

export const STORIES: Record<Case["id"], Story> = {
  "task_095-qwen3-8-max-1": {
    name: "Savings interest",
    quote: "I only got $450 in interest last month. That seems really low.",
    why: "The AI agent had the right interest rate, but did the sum wrong.",
    slip: [["Interest for the month", 4], ["Already paid", 5]],
  },
  "task_073-claude-fable-5-2": {
    name: "ATM fee refund",
    quote: "something seems off with my ATM fees",
    why: "The bank had charged $1.50 extra. The AI agent refunded $4.50.",
    slip: [["ATM fee on 15 November", 3]],
  },
  "task_048-claude-opus-4-5-4": {
    name: "Card credit",
    quote: "I need to close several of my credit cards.",
    why: "The bank gives $5 to keep this card. The AI agent gave $20.",
    slip: [["Card", 0], ["Type of card", 1]],
  },
  "task_095-claude-fable-5-2": {
    name: "Savings interest",
    quote: "I only got $450 in interest last month. That seems really low.",
    why: "Same customer, another AI agent. This one did the sum right.",
    slip: [["Interest for the month", 4], ["Already paid", 5]],
  },
  "task_097-claude-opus-4-5-2": {
    name: "Savings interest",
    quote: "Something is definitely wrong here.",
    why: "The check missed this one. The bank's rule can be read in two ways.",
    slip: [["Interest for the month", 5], ["Already paid", 6]],
  },
};
