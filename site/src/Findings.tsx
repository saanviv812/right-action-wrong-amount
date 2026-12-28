import cost from "../../results/live_cost.json";
import live from "../../results/live_payments.json";
import speed from "../../results/check_speed.json";
import { count, dollars, modelName, percent } from "./format";
import share from "./share.json";
import type { Replay, Results } from "./types";

const inBar = (value: number, all: number) => ({ "--share": value / all }) as React.CSSProperties;

function Statement({ replay, title, shares = true }: { replay: Replay; title: string; shares?: boolean }) {
  const { wrong, correct, wrong_but_allowed: passed, "no matching action": noMatch } = replay.money_moving;
  const share = (part: number, all: number) => (shares ? percent(part, all) : "");
  const twoWays = passed.policy_has_two_readings;
  return (
    <table className="statement">
      <caption>{title}</caption>
      <thead>
        <tr>
          <th scope="col">Payments by the AI agents</th>
          <th scope="col">Count</th>
          <th scope="col">{shares ? "Share" : <span className="sr-only">Share</span>}</th>
        </tr>
      </thead>
      <tbody>
        <tr className="group">
          <th scope="row">Wrong amount</th>
          <td>{count(wrong.amounts)}</td>
          <td />
        </tr>
        <tr>
          <th scope="row">stopped by the check</th>
          <td>{count(wrong.held)}</td>
          <td>{share(wrong.held, wrong.amounts)}</td>
        </tr>
        {twoWays > 0 && (
          <tr>
            <th scope="row">not stopped, because the bank's rule is not clear</th>
            <td>{count(twoWays)}</td>
            <td>{share(twoWays, wrong.amounts)}</td>
          </tr>
        )}
        {passed.other > 0 && (
          <tr>
            <th scope="row">not stopped, for another reason</th>
            <td>{count(passed.other)}</td>
            <td>{share(passed.other, wrong.amounts)}</td>
          </tr>
        )}
        {wrong.not_covered > 0 && (
          <tr>
            <th scope="row">not stopped, because the check has no rule for that card credit</th>
            <td>{count(wrong.not_covered)}</td>
            <td>{share(wrong.not_covered, wrong.amounts)}</td>
          </tr>
        )}
        <tr className="group">
          <th scope="row">Correct amount</th>
          <td>{count(correct.amounts)}</td>
          <td />
        </tr>
        <tr>
          <th scope="row">stopped by mistake</th>
          <td>{count(correct.held)}</td>
          <td>{share(correct.held, correct.amounts)}</td>
        </tr>
        <tr className="group">
          <th scope="row">Payment the benchmark does not expect ({dollars(noMatch.dollars_proposed)})</th>
          <td>{count(noMatch.amounts)}</td>
          <td />
        </tr>
        <tr>
          <th scope="row">stopped by the check</th>
          <td>{count(noMatch.held)}</td>
          <td>{share(noMatch.held, noMatch.amounts)}</td>
        </tr>
      </tbody>
    </table>
  );
}

function ByModel({ replay }: { replay: Replay }) {
  const rows = Object.entries(replay.by_run)
    .map(([run, n]) => ({ name: modelName(run.split("_")[0]), wrong: n.wrong, all: n.wrong + n.correct }))
    .filter((r) => r.all >= 20)
    .sort((a, b) => a.name.localeCompare(b.name));
  return (
    <figure className="by-model">
      <figcaption>
        <p>
          All {rows.length} AI models with 20 or more payments got some amounts wrong. The numbers show wrong payments
          out of all payments, in order of name. They come from {replay.money_moving.wrong.requests} customer requests.
        </p>
      </figcaption>
      <ol>
        {rows.map((r) => (
          <li key={r.name}>
            <span className="model">{r.name}</span>
            <span className="bar" style={inBar(r.wrong, r.all)} />
            <span className="value">
              {r.wrong} of {r.all}
            </span>
          </li>
        ))}
      </ol>
    </figure>
  );
}

/** A few amounts on one scale, so the reader can compare the lengths. */
function Bars({ rows, wrong }: { rows: { label: string; value: number; shown: string }[]; wrong?: boolean }) {
  const longest = Math.max(...rows.map((row) => row.value));
  return (
    <ul className={wrong ? "bars wrong" : "bars"}>
      {rows.map((row) => (
        <li key={row.label}>
          <span className="bar-label">{row.label}</span>
          <strong>{row.shown}</strong>
          <span className="bar" style={inBar(row.value, longest)} />
        </li>
      ))}
    </ul>
  );
}

/** One payment from a real chat of my agent: it is stopped once, corrected and paid. */
function LiveChat() {
  const [first, second] = live.filter((p) => p.request === "task_096");
  const steps: ["agent" | "check", string, string, string?][] = [
    ["agent", dollars(first.amount), "The AI agent reads the bank's rules and wants to pay this amount."],
    ["check", dollars(first.allowed[0]), "My check calculates the amount from the bank's records. The two are different, so no money is sent. The agent is told the correct amount.", "Stopped"],
    ["agent", dollars(second.amount), "The AI agent now sends the amount my check gave."],
    ["check", dollars(second.allowed[0]), "Now the two are the same, so the money is sent.", "Paid"],
  ];
  return (
    <figure className="live">
      <div className="lanes">
        <p>AI agent: runs on a language model, which can get sums wrong</p>
        <p>My check: normal Python code, no AI in it</p>
      </div>
      <ol>
        {steps.map(([who, amount, text, word], i) => (
          <li key={i} className={who}>
            <p className="live-amount">
              <span className="who">{who === "agent" ? "AI agent" : "My check"}</span>
              {amount}
              {word && <strong className={word === "Stopped" ? "word stopped" : "word"}>{word}</strong>}
            </p>
            <p>{text}</p>
          </li>
        ))}
      </ol>
      <figcaption className="note">
        The customer is simulated and had asked about their savings interest. My check covers savings interest, ATM fee refunds
        and the credit a bank gives for keeping a card.
      </figcaption>
    </figure>
  );
}

export function HowItWorks() {
  return (
    <section className="tile soft" id="how" aria-labelledby="how-title">
      <div className="wrap">
        <h2 id="how-title">What happens after a payment is stopped</h2>
        <p className="lead">
          The AI agent is told why and tries again. After two stops, a bank employee decides. I also built my own AI agent, and this
          is one of its payments.
        </p>
        <LiveChat />
      </div>
    </section>
  );
}

const EXAMPLE = `from payment_check import PaymentCheck

def refund_due(payment):
    order = ORDERS[payment["order_id"]]
    return order["price"] - order["used_coupon"]

check = PaymentCheck(
    rules={"refund": refund_due},
    send=send_money,
    customer=owner_of_order,
    pays_to="order_id",
)

check.pay("refund", {"order_id": "A17", "amount": "900"})
# stopped. The rule gives 750, not 900. No money was sent.`;

const TOOLS = [
  ["Python", "calculates the correct amount, exact to the cent"],
  ["LangGraph", "runs the AI agent step by step"],
  ["MCP (Model Context Protocol)", "connects the AI agent to the bank's tools. My check sits here, so the agent cannot send a refund or credit without it"],
  ["FastAPI", "lets another app send a payment and get back the check's answer"],
  ["React", "shows this page"],
  ["GitHub Actions", "runs the tests on Windows and Linux after every change in the code"],
];

export function Findings({ results, repo }: { results: Results; repo: string }) {
  const main = results.open;
  const final = results.sealed;
  const { wrong, correct, size_of_errors: size } = main.money_moving;
  const rules = main.wrong_by_rule;
  const figures = main.recorded_figures;
  const total = Number(size.dollars_too_much) + Number(size.dollars_too_little);
  const { "money-moving calls": calls, decided } = main.coverage;
  const cents = (value: number) => `${(100 * value).toFixed(1)} cents`;
  const per1000 = (each: number) => `$${count(Math.round(1000 * each))}`;
  const [cheapest, costliest] = cost.cheapest_and_costliest_chat;
  const measured = [
    [
      `${speed.version_2.average_ms.toFixed(1)} ms`,
      "to check a payment, with no model cost.",
      `A second AI model could have checked the first one, but it would add a cost and a wait to every payment, and it can get a sum wrong too. The bank's rules are fixed, so I used code. 95% of payments are checked within ${speed.version_2.p95_ms.toFixed(1)} ms.`,
    ],
    [
      cents(cost.dollars_per_chat_with_cache),
      "of model cost for one chat with my AI agent.",
      `At every step the agent reads the bank's rules and the whole chat again, and each reading is charged. Only the end of this text is new, so the model service reuses the rest at a tenth of the price. This is called prompt caching, and it covered ${percent(cost.share_from_cache, 1)} of the text. At the full price a chat would cost ${cents(cost.dollars_per_chat_without_cache)}. For 1,000 such chats, that is ${per1000(cost.dollars_per_chat_with_cache)} and not ${per1000(cost.dollars_per_chat_without_cache)}.`,
    ],
    [
      `${share.payment_tests}`,
      "payments that were held back are now tests.",
      "Each one is saved with its bank records and the correct answer. They all run again after every change in the code, so if I break a rule, I know before it is used.",
    ],
  ];
  return (
    <>
      <section className="tile deep" id="result" aria-labelledby="result-title">
        <div className="wrap">
          <h2 id="result-title">
            Wrong refunds and credits fell from {dollars(share.wrong_money)} to {dollars(share.sent_version_2)}
          </h2>
          <p className="lead">
            I ran my check on {count(main.conversations)} saved chats between AI agents and simulated bank customers, from a public test
            called tau2-bench. This is the wrong money that still goes out.
          </p>
          <Bars
            wrong
            rows={[
              { label: "Without my check", value: Number(share.wrong_money), shown: dollars(share.wrong_money) },
              { label: "First version", value: Number(share.sent_version_1), shown: dollars(share.sent_version_1) },
              { label: "Second version", value: Number(share.sent_version_2), shown: dollars(share.sent_version_2) },
            ]}
          />
          <div className="story">
            <p>
              My first version stopped {count(wrong.held)} of the {count(wrong.amounts)} wrong amounts and none of the{" "}
              {count(correct.amounts)} correct ones. Then I found that some payments, worth {dollars(share.not_due_dollars)}, should not
              have been made at all. My check looked only at the amount, so most of these went through.
            </p>
            <p>
              So in the second version, a refund or credit with no fixed amount in the bank's rules waits for a bank employee. This
              holds back {(100 * share.share_version_2).toFixed(1)}% of the wrong money, and no correct payment was refused. The
              check stopped {dollars(share.dollars_stopped)} by itself, and {dollars(share.dollars_waiting)} waits until an employee
              decides.
            </p>
          </div>
          <p className="note">
            Wrong money is what was paid too much or too little, plus payments that should not have been made. Card payments and
            transfers are not counted, because the customer chooses the amount. In the second version,{" "}
            {share.correct_waiting} of the {count(correct.amounts)} correct payments waited for an employee. These are the 77 customer
            requests I used while building. One request gave {percent(share.largest_request, 1)} of the error in wrong amounts, and
            one single chat gave {dollars(share.largest_chat)}. Without both, the second version holds back{" "}
            {percent(share.without_both_version_2, 1)}.
          </p>
          {final && (
            <div className="final">
              <h3>Final test on requests I had kept aside</h3>
              <p>
                Before building, I picked 20 customer requests at random and did not open them until the first version was
                finished. One of the 20 needed a payment that my check covers, and many AI agents tried it. All{" "}
                {final.money_moving.wrong.held} wrong payments were stopped, and all {final.money_moving.correct.amounts} correct
                ones went through. My plan asks for at least three such requests before the check may stop payments by itself, so in
                a bank the staff would approve first.
              </p>
            </div>
          )}
        </div>
      </section>

      <section className="tile" aria-labelledby="guard-title">
        <div className="wrap">
          <h2 id="guard-title">Guardrails and feedback loops</h2>
          <p className="lead">How a mistake is stopped, and how it is used to do better next time.</p>
          <div className="pairs">
            <div>
              <h3>Guardrails stop a bad payment before the money is sent</h3>
              <p>
                <strong>The second version stopped {count(share.stopped)} payments</strong> in the saved chats, because the amount
                was wrong or the account was already paid.
              </p>
              <p>
                <strong>It sent {count(share.waiting)} more to a bank employee,</strong> because the bank has no fixed amount for the
                payment, or the same customer already had two stops.
              </p>
            </div>
            <div>
              <h3>Feedback loops use a mistake to make the next result better</h3>
              <p>
                <strong>In the chat, the agent gets the reason and tries again.</strong> In one of my live
                chats, two payments were stopped, and each time the agent then sent the correct amount.
              </p>
              <p>
                <strong>After the chat, the payment can become a test.</strong> It is saved with its bank records, and the correct
                answer is added with one command.
              </p>
            </div>
          </div>
        </div>
      </section>

      <section className="tile soft" id="numbers" aria-labelledby="numbers-title">
        <div className="wrap">
          <h2 id="numbers-title">Speed, cost and tests</h2>
          <dl className="numbers">
            {measured.map(([figure, what, why]) => (
              <div key={figure}>
                <dt>{figure}</dt>
                <dd>
                  <strong>{what}</strong> {why}
                </dd>
              </div>
            ))}
          </dl>
          <p className="note">
            Speed is for {count(speed.payments)} saved payments, {speed.rounds} times each, on my laptop, with the bank's records
            already loaded. A millisecond is a thousandth of a second. Cost is the average of {cost.chats} live chats, which cost{" "}
            {cents(cheapest)} to {cents(costliest)} each. It is worked out from the text the model read, at the public price of Gemini
            3.5 Flash-Lite. I used the free plan.
          </p>
        </div>
      </section>

      <section className="tile" id="use" aria-labelledby="use-title">
        <div className="wrap">
          <h2 id="use-title">Use it with your own AI agent</h2>
          <p className="lead">
            A bank, a payments app or a shop can write its own rule in a few lines. The check, the two stops and the employee's
            approval work around it.
          </p>
          <pre tabIndex={0} aria-label="Python example">
            <code>{EXAMPLE}</code>
          </pre>
          <p className="note">
            I tested the bank's rules on the saved chats. The shop is an example with sample orders.{" "}
            <a href={`${repo}/blob/main/examples/shop_refund.py`}>Run the full example</a>
          </p>
        </div>
      </section>

      <section className="tile soft" aria-labelledby="launch-title">
        <div className="wrap launch">
          <div>
            <h2 id="launch-title">How I would launch it in a bank</h2>
            <p>
              A bank has its own rules and records, so I would add those first. In the beginning, the staff would approve every
              refund and credit, and see the check's amount next to the AI agent's amount.
            </p>
            <p>
              For each type of payment, the check starts stopping payments by itself only after the staff have reviewed enough of
              them. If it stops more than 10% of the correct payments in any week, it goes back to staff approval.
            </p>
            <p className="code-link">
              <a href={`${repo}/blob/main/LAUNCH.md`}>Read the launch plan</a>
            </p>
          </div>
          <div>
            <h2 id="tools-title">What I built it with</h2>
            <dl className="tools">
              {TOOLS.map(([tool, use]) => (
                <div key={tool}>
                  <dt>{tool}</dt>
                  <dd>{use}</dd>
                </div>
              ))}
            </dl>
          </div>
        </div>
      </section>

      <section className="tile more" aria-labelledby="more-title">
        <div className="wrap">
          <h2 id="more-title">More details</h2>
          <details>
            <summary>What the check covers</summary>
            <p>
              In the saved chats, money moved {count(calls)} times, and the check had a rule for {count(decided)} of them (
              {percent(decided, calls)}). Most of the others are card payments and transfers, where the customer decides the amount.
            </p>
            <p>
              The first version stopped {rules["ATM fees"].held} of {rules["ATM fees"].amounts} wrong ATM fee refunds,{" "}
              {rules["savings interest"].held} of {rules["savings interest"].amounts} wrong interest payments and{" "}
              {rules["retention credit"].held} of {rules["retention credit"].amounts} wrong card credits. Most of the others were
              not stopped because one bonus rule of the bank can be read in two ways, and the check allows both amounts.
            </p>
            <p>
              If a savings account has more than one interest payment in its records, or a checking account has other fees, the rule
              gives no answer. In the second version, that payment waits for an employee.
            </p>
            <p>
              Some numbers are only written in the bank's records and no money is sent, such as the most a customer can lose in a
              card dispute. The check flagged {count(figures.wrong.held)} of {count(figures.wrong.amounts)} wrong numbers of this
              type and {count(figures.correct.held)} of {count(figures.correct.amounts)} correct ones.
            </p>
          </details>
          <details>
            <summary>How the test was done</summary>
            <p>
              The saved chats cover 77 customer requests, each answered many times by different AI models. The wrong payments came
              from {wrong.requests} of these requests. The {count(correct.amounts)} correct payments are repeats of{" "}
              {correct.different_payments} different ones. The AI agents gave a refund or credit in{" "}
              {count(share.chats_with_a_payment)} of the {count(main.conversations)} chats. I built the check using these requests and kept 20 others for the final
              test. The second version ran on the 77 requests. Without the one request that gave most of the error, the
              first version holds back {percent(share.others_version_1, 1)} of the wrong money and the second{" "}
              {percent(share.others_version_2, 1)}. Without the one chat with the most wrong money, it is{" "}
              {percent(share.without_chat_version_1, 1)} and {percent(share.without_chat_version_2, 1)}.
            </p>
            <p>
              The wrong amounts were off by {dollars(total)} in total, and half of them by {dollars(size.median_gap)} or less. The
              customer got too much {count(size.paid_too_much)} times and too little {count(size.paid_too_little)} times.
            </p>
            <p>My own agent ran in 10 live chats, 5 with the check and 5 without.</p>
          </details>
          <details>
            <summary>All test numbers of the first version</summary>
            <div className="tables">
              <Statement replay={main} title="First test: 77 customer requests, used while building" />
              {final && <Statement replay={final} title="Final test: 20 customer requests, kept aside" shares={false} />}
            </div>
            {final && (
              <p>
                I ran the final test one time, after the first version was finished. The check could test{" "}
                {final.coverage.decided} of the {final.coverage["money-moving calls"]} times money moved. Most of the others were
                transfers between accounts.
              </p>
            )}
          </details>
          <details>
            <summary>Wrong payments by AI model</summary>
            <ByModel replay={main} />
          </details>
        </div>
      </section>
    </>
  );
}
