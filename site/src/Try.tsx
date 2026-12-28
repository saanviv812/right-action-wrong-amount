import { useState } from "react";
import type { ReactNode } from "react";
import { cannotApprove, interestDue, MAX_STOPS, NEW_CHAT, pay, rateParts, show } from "./check";
import type { Answer, Customer, Kind, Rules } from "./check";
import { Cheque, Stamp } from "./Paper";
import table from "./rules.json";

const rules = table as unknown as Rules;
const KINDS: [Kind, string][] = [
  ["interest", "Interest"],
  ["card", "Keep a card"],
  ["goodwill", "Say sorry"],
];
const START: Customer = { savings: "Gold Account", balance: "96,000", checking: "Green Account", card: "EcoCard", paid: "450" };
const FIRST_AMOUNT: Record<Kind, string> = { interest: "203.40", card: "20", goodwill: "15" };
const plain = (text: string) => text.replace(/[$,\s]/g, "");
const isMoney = (text: string) => /^\d{1,9}(\.\d{1,2})?$/.test(plain(text));
const isNumber = (text: string) => /^[+-]?(\d+\.?\d*|\.\d+)$/.test(plain(text));
const LARGEST = 999_999_999;
const rate = (thousandths: bigint) => `${Number(thousandths) / 1000}%`;
const sentence = (text: string) => `${text[0].toUpperCase()}${text.slice(1)}.`;

const ABOUT: Record<Kind, string> = {
  interest: "The customer says their savings interest for last month is too low. Send $203.40 first. My check will tell you the correct amount, and then you can send that.",
  card: "The customer wants to close a credit card. If they keep it, the bank gives them a small fixed amount. Send $20 first, and my check will tell you the correct amount.",
  goodwill: "The customer had a bad experience and you want to give them some money. The bank's rules have no fixed amount for this. Send any amount and see what happens.",
};

function Choice({ label, value, options, none, change }: {
  label: string; value: string | null; options: string[]; none?: boolean; change: (value: string | null) => void;
}) {
  return (
    <label>
      <span>{label}</span>
      <select value={value ?? ""} onChange={(e) => change(e.target.value || null)}>
        {none && <option value="">None</option>}
        {options.map((name) => (
          <option key={name}>{name}</option>
        ))}
      </select>
    </label>
  );
}

function Money({ label, value, change }: { label: string; value: string; change: (value: string) => void }) {
  const wrong = !isMoney(value);
  return (
    <label>
      <span>{label}</span>
      <input inputMode="decimal" maxLength={14} value={value} onFocus={(e) => e.target.select()} aria-invalid={wrong} onChange={(e) => change(e.target.value)} />
      {wrong && <em>Enter an amount, for example 450.25</em>}
    </label>
  );
}

function yearlyRate(customer: Customer) {
  const { base, checking, card } = rateParts(rules, customer);
  return rate(base + checking + card);
}

/** How the check got its amount, in one sentence. */
function sum(customer: Customer) {
  const month = interestDue(rules, { ...customer, paid: "0" }).map(show).join(" or ");
  const paid = show(Number(plain(customer.paid)).toFixed(2));
  return `One month of interest at ${yearlyRate(customer)} a year is ${month}, and ${paid} was already paid.`;
}

export function Try() {
  const [kind, setKind] = useState<Kind>("interest");
  const [customer, setCustomer] = useState(START);
  const [amount, setAmount] = useState(FIRST_AMOUNT.interest);
  const [chat, setChat] = useState(NEW_CHAT);
  const [answer, setAnswer] = useState<Answer | null>(null);
  const [approved, setApproved] = useState(false);
  const [help, setHelp] = useState(""); // a typing mistake, which is not a payment and does not use a stop

  const clear = () => {
    setHelp("");
    setAnswer(null);
    setApproved(false);
  };
  // Other records mean another customer, so the chat starts again.
  const edit = (change: Partial<Customer>) => {
    setCustomer({ ...customer, ...change });
    setChat(NEW_CHAT);
    clear();
  };
  const pick = (next: Kind) => {
    setKind(next);
    setAmount(FIRST_AMOUNT[next]);
    // Another type of payment is a new customer with a new chat.
    edit(next === "card" && !customer.card ? { card: rules.cards[0] } : {});
  };
  const mistake = () => {
    if (kind === "interest" && !(isMoney(customer.balance) && isMoney(customer.paid)))
      return "First enter both amounts in the customer's bank records.";
    if (!isNumber(amount)) return "Enter an amount, for example 98.50";
    if (Math.abs(Number(plain(amount))) > LARGEST) return "This amount is too large to try here.";
    return "";
  };
  const send = () => {
    const found = mistake();
    if (found) {
      clear();
      setHelp(found);
      return;
    }
    const step = pay(rules, customer, chat, kind, amount);
    setChat(step.chat);
    setAnswer(step.answer);
    setApproved(false);
  };

  const waiting = answer?.result === "waiting" && !approved;
  const refused = waiting ? cannotApprove(chat, kind, amount) : "";
  const approve = () => {
    setApproved(true);
    setChat({ ...chat, paid: [...chat.paid, kind === "card" ? "card" : "savings"] });
  };

  const stamp: Record<Answer["result"], ReactNode> = {
    paid: <Stamp stopped={false} word="Paid" reason="amounts match" />,
    stopped: <Stamp stopped word="Stopped" reason="no money sent" />,
    waiting: <Stamp stopped={false} word="Waiting" reason="for an employee" />,
  };

  return (
    <div className="try">
      <div className="chips" role="group" aria-label="Type of payment">
        {KINDS.map(([id, name]) => (
          <button key={id} aria-pressed={kind === id} onClick={() => pick(id)}>
            {name}
          </button>
        ))}
      </div>
      <p className="task">{ABOUT[kind]}</p>
      <div className="try-desk">
        <fieldset className="slip records">
          <legend>Customer's bank records</legend>
          {kind === "interest" && (
            <>
              <Money label="Money in savings ($)" value={customer.balance} change={(v) => edit({ balance: v })} />
              <Money label="Interest already paid ($)" value={customer.paid} change={(v) => edit({ paid: v })} />
              <p className="fact">
                <span>Interest rate for a year</span> <strong>{yearlyRate(customer)}</strong>
              </p>
              <details>
                <summary>Change the customer's accounts</summary>
                <Choice label="Savings account" value={customer.savings} options={Object.keys(rules.base)} change={(v) => edit({ savings: v! })} />
                <Choice label="Checking account" none value={customer.checking} options={Object.keys(rules.checking)} change={(v) => edit({ checking: v })} />
                <Choice label="Credit card" none value={customer.card} options={rules.cards} change={(v) => edit({ card: v })} />
              </details>
            </>
          )}
          {kind === "card" && (
            <Choice label="Credit card" value={customer.card} options={rules.cards} change={(v) => edit({ card: v })} />
          )}
          {kind === "goodwill" && <p>For this payment there is nothing in the records to calculate from.</p>}
        </fieldset>
        <Cheque title="You want to pay">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              send();
            }}
          >
            <label className="amount-field">
              <span className="sr-only">Amount to pay in dollars</span>
              <span aria-hidden="true">$</span>
              <input inputMode="decimal" maxLength={14} value={amount} aria-invalid={help !== ""} onFocus={(e) => e.target.select()} onChange={(e) => { setAmount(e.target.value); clear(); }} />
            </label>
            <div className="send-row">
              <button className="send">Send payment</button>
              {answer && (approved ? <Stamp stopped={false} word="Paid" reason="employee approved" /> : stamp[answer.result])}
            </div>
          </form>
          <div className="answer" role="status">
            {help && <p>{help}</p>}
            {answer && (
              <>
                <p>
                  <strong>{approved ? "A bank employee approved your payment." : sentence(answer.reason)}</strong>
                </p>
                {kind === "interest" && answer.allowed.length > 0 && <p>{sum(customer)}</p>}
              </>
            )}
          </div>
          {waiting && (refused ? <p>{refused}</p> : <button className="send" onClick={approve}>Approve as the employee</button>)}
        </Cheque>
      </div>
      {(chat.stops > 0 || chat.paid.length > 0) && (
        <p className="stops">
          {chat.stops > 0 && (
            <>
              <strong>
                {chat.stops} of {MAX_STOPS} stops used.
              </strong>{" "}
              {answer?.result === "paid"
                ? "This payment is done."
                : chat.stops < MAX_STOPS
                ? "Send another amount. After two stops, a bank employee has to approve every payment to this customer."
                : "Now a bank employee has to approve every payment to this customer, even a correct one."}
            </>
          )}
          <button className="text-button" onClick={() => { setChat(NEW_CHAT); clear(); }}>
            Start again with a new chat
          </button>
        </p>
      )}
    </div>
  );
}
