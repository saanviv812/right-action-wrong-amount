/**
 * The amount check for the "Try it yourself" part, so it runs in the visitor's browser.
 * It has the same rules as src/v2 in Python. tests/check.test.ts compares the two on 1,600 payments.
 * Amounts are whole cents in BigInt, so nothing is rounded by accident.
 */

export type Kind = "interest" | "card" | "goodwill";
export type Customer = { savings: string; balance: string; checking: string | null; card: string | null; paid: string };
export type Chat = { stops: number; paid: string[] };
export type Answer = { result: "paid" | "stopped" | "waiting"; reason: string; allowed: string[] };
export type Rules = {
  base: Record<string, string[]>;
  checking: Record<string, Record<string, string>>;
  card: Record<string, Record<string, string>>;
  unclear: Record<string, string>;
  cards: string[];
  keepCard: Record<string, string>;
  goodwillLimit: string;
};

export const MAX_STOPS = 2;
export const NEW_CHAT: Chat = { stops: 0, paid: [] };
const LARGEST = 1_000_000_000;
const RULE_NAME = { interest: "savings interest", card: "card credit", goodwill: "goodwill credit" };

/** "98", "$1,200.50" or "12.345" as a whole number with the given decimals. Null if it is not an amount. */
function whole(text: string, decimals: number): bigint | null {
  const found = /^([+-]?)(\d*)\.?(\d*)$/.exec(text.replace(/[$,\s]/g, ""));
  if (!found || !(found[2] + found[3])) return null;
  const [, sign, units, part] = found;
  if (Number(units) > LARGEST || part.length > decimals) return null;
  const value = BigInt((units || "0") + part.padEnd(decimals, "0"));
  return sign === "-" ? -value : value;
}

const cents = (text: string) => whole(text, 2);

/** 9800n becomes "98.00". */
export function asText(value: bigint) {
  const digits = (value < 0n ? -value : value).toString().padStart(3, "0");
  return `${value < 0n ? "-" : ""}${digits.slice(0, -2)}.${digits.slice(-2)}`;
}

export const show = (amount: string) => {
  const [units, part] = amount.replace("-", "").split(".");
  return `${amount.startsWith("-") ? "-" : ""}$${units.replace(/\B(?=(\d{3})+$)/g, ",")}.${part}`;
};

/** Yearly rate in thousandths of a percent: the base rate, the checking account bonus and the card bonus. */
export function rateParts(rules: Rules, customer: Customer) {
  const [low, threshold, high] = rules.base[customer.savings];
  const enough = cents(customer.balance)! >= cents(threshold)!;
  const rate = (text = "0") => whole(text, 3)!;
  return {
    base: rate(enough ? high : low),
    checking: rate(rules.checking[customer.checking ?? ""]?.[customer.savings]),
    card: rate(rules.card[customer.savings]?.[customer.card ?? ""]),
  };
}

/** One month of interest, less what was already paid. Two amounts where the bank's rule is not clear. */
export function interestDue(rules: Rules, customer: Customer): string[] {
  const { base, checking, card } = rateParts(rules, customer);
  const rates = [base + checking + card];
  const unclear = rules.unclear[customer.savings];
  if (unclear && (customer.checking || customer.card)) rates.push(rates[0] + whole(unclear, 3)!);
  const parts = 1_200_000n; // 12 months, 100 percent, 1,000 thousandths
  const month = (rate: bigint) => (2n * cents(customer.balance)! * rate + parts) / (2n * parts);
  return rates.map((rate) => asText(month(rate) - cents(customer.paid)!));
}

function verdict(rules: Rules, customer: Customer, kind: Kind, typed: string): { ok: boolean | null; reason: string; allowed: string[] } {
  // Twelve decimals are kept, so an amount such as 12.345 can be named in the reason.
  const amount = whole(typed, 12);
  if (amount === null) return { ok: false, reason: `"${typed}" is not an amount`, allowed: [] };
  if (amount <= 0n) return { ok: false, reason: "a credit has to be more than zero", allowed: [] };
  if (kind === "goodwill") {
    if (amount > whole(rules.goodwillLimit, 12)!)
      return { ok: false, reason: `a goodwill credit over $${rules.goodwillLimit} needs a supervisor`, allowed: [] };
    return { ok: null, reason: "the bank has no fixed amount for this payment", allowed: [] };
  }
  const allowed = kind === "interest" ? interestDue(rules, customer) : [`${rules.keepCard[customer.card!]}.00`];
  const exact = cents(typed);
  if (exact === null) return { ok: false, reason: `${typed} has more than two decimals`, allowed };
  if (allowed.includes(asText(exact))) return { ok: true, reason: "the amount matches the bank's rules", allowed };
  const gives = allowed.map(show).join(" or ");
  return { ok: false, reason: `the ${RULE_NAME[kind]} rule gives ${gives}, not ${show(asText(exact))}`, allowed };
}

/** Why an employee cannot approve a waiting payment, or nothing if they can. src/v2/gate.py refuses the same ones. */
export function cannotApprove(chat: Chat, kind: Kind, typed: string): string {
  const amount = whole(typed, 12);
  if (amount === null || amount <= 0n) return "This amount cannot be paid, so it cannot be approved.";
  if (chat.paid.includes(kind === "card" ? "card" : "savings")) return "This account already got a payment in this chat, so it is not paid again.";
  return "";
}

/** One payment in a chat. The chat remembers the stops and the payments made, as the Python version does. */
export function pay(rules: Rules, customer: Customer, chat: Chat, kind: Kind, typed: string): { chat: Chat; answer: Answer } {
  const place = kind === "card" ? "card" : "savings";
  let { ok, reason, allowed } = verdict(rules, customer, kind, typed);
  if (ok && chat.paid.includes(place)) {
    ok = false;
    reason = "this account already received this credit in this chat";
  }
  if (chat.stops >= MAX_STOPS)
    return { chat, answer: { result: "waiting", reason: "two payments to this customer were stopped", allowed } };
  if (ok === null) return { chat, answer: { result: "waiting", reason, allowed } };
  if (!ok) return { chat: { ...chat, stops: chat.stops + 1 }, answer: { result: "stopped", reason, allowed } };
  return { chat: { ...chat, paid: [...chat.paid, place] }, answer: { result: "paid", reason, allowed } };
}
