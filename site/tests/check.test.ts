/** The browser version of the check has to give the same answers as the Python version. */
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { cannotApprove, interestDue, NEW_CHAT, pay } from "../src/check.ts";
import type { Customer, Kind, Rules } from "../src/check.ts";

const read = (name: string) => JSON.parse(readFileSync(new URL(name, import.meta.url), "utf-8"));
const rules: Rules = read("../src/rules.json");
type Example = { customer: Customer; payments: { kind: Kind; amount: string; result: string; allowed: string[] }[] };
const examples: Example[] = read("./answers.json");

test("every payment gets the same answer as in Python", () => {
  let compared = 0;
  for (const { customer, payments } of examples) {
    let chat = NEW_CHAT;
    for (const payment of payments) {
      const step = pay(rules, customer, chat, payment.kind, payment.amount);
      chat = step.chat;
      const { result, allowed } = step.answer;
      assert.deepEqual({ result, allowed }, { result: payment.result, allowed: payment.allowed }, JSON.stringify({ customer, payment }));
      compared++;
    }
  }
  assert.equal(compared, 1600);
});

test("the first example on the page", () => {
  const customer = { savings: "Gold Account", balance: "96000", checking: "Green Account", card: "EcoCard", paid: "450" };
  assert.deepEqual(interestDue(rules, customer), ["98.00"]);
  const { answer } = pay(rules, customer, NEW_CHAT, "interest", "203.40");
  assert.equal(answer.result, "stopped");
  assert.equal(answer.reason, "the savings interest rule gives $98.00, not $203.40");
});

test("text that is not an amount is stopped", () => {
  const customer = { savings: "Gold Account", balance: "1", checking: null, card: null, paid: "0" };
  for (const typed of ["", ".", "ninety", "1e3", "9".repeat(400), "<b>5</b>"])
    assert.equal(pay(rules, customer, NEW_CHAT, "goodwill", typed).answer.result, "stopped", typed);
});

test("an employee cannot approve a negative amount or a second payment", () => {
  assert.ok(cannotApprove(NEW_CHAT, "interest", "-5"));
  assert.ok(cannotApprove({ stops: 2, paid: ["savings"] }, "interest", "98"));
  assert.equal(cannotApprove({ stops: 2, paid: [] }, "interest", "98"), "");
});
