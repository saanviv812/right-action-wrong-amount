import type { ReactNode } from "react";
import { count, dollars, modelName, percent } from "./format";
import share from "./share.json";
import type { Replay, Results } from "./types";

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
    .sort((a, b) => a.wrong / a.all - b.wrong / b.all);
  return (
    <figure className="by-model">
      <figcaption>
        <p>
          All {rows.length} AI models with 20 or more payments got some amounts wrong. The numbers show wrong payments
          out of all payments. They come from only {replay.money_moving.wrong.requests} customer requests, so this is
          not a ranking of the models.
        </p>
      </figcaption>
      <ol>
        {rows.map((r) => (
          <li key={r.name}>
            <span className="model">{r.name}</span>
            <span className="bar" style={{ "--share": r.wrong / r.all } as React.CSSProperties} />
            <span className="value">
              {r.wrong} of {r.all}
            </span>
          </li>
        ))}
      </ol>
    </figure>
  );
}

/** Three counts on one scale, so the reader can compare the lengths. */
function Effect({ replay }: { replay: Replay }) {
  const { wrong, correct } = replay.money_moving;
  const rows = [
    { label: "Wrong payments without my check", value: wrong.amounts, of: "", kind: "wrong" },
    { label: "Wrong payments with my check", value: wrong.amounts - wrong.held, of: "", kind: "wrong" },
    { label: "Correct payments stopped", value: correct.held, of: ` of ${count(correct.amounts)}`, kind: "" },
  ];
  return (
    <ul className="effect">
      {rows.map((row) => (
        <li key={row.label}>
          <span className="effect-label">{row.label}</span>
          <span className={`effect-bar ${row.kind}`} style={{ "--share": row.value / wrong.amounts } as React.CSSProperties} />
          <strong>
            {count(row.value)}
            <small>{row.of}</small>
          </strong>
        </li>
      ))}
    </ul>
  );
}

/** What each part of the system does, in the order a payment passes through it. */
const STEPS = [
  ["The customer sends a message", "For example, they say that their savings interest is too low."],
  [
    "The AI agent decides the payment",
    "It is a chatbot that runs on a language model. It reads the bank's rules, replies to the customer and enters an amount. It can calculate wrongly.",
  ],
  [
    "My check calculates the amount again",
    "This part is normal Python code, not AI. It takes the balance, interest rate and fees from the bank's records and calculates the payment by the bank's rules. It covers savings interest, ATM fee refunds and the credit for keeping a card. Payments with no rule go through and are marked 'not checked'.",
  ],
  [
    "The two amounts are compared",
    "If they are the same, the money is sent. If they are different, the payment is stopped and the AI agent is told to check again. After two stops, the AI agent has to pass the customer to a bank employee.",
  ],
];

const TOOLS = [
  ["Python", "calculates the correct amount, exact to the cent"],
  ["LangGraph", "runs the AI agent step by step"],
  ["MCP (Model Context Protocol)", "connects the AI agent to the bank's tools. My check sits here, so the AI agent cannot send a covered payment without it"],
  ["FastAPI", "lets another app send a payment and get back the check's answer"],
  ["React", "shows this page"],
];

export function Findings({ results, repo, children }: { results: Results; repo: string; children: ReactNode }) {
  const main = results.open;
  const final = results.sealed;
  const { wrong, correct, size_of_errors: size, "no matching action": notDue } = main.money_moving;
  const rules = main.wrong_by_rule;
  const figures = main.recorded_figures;
  const total = Number(size.dollars_too_much) + Number(size.dollars_too_little);
  const { "money-moving calls": calls, decided } = main.coverage;
  return (
    <>
      <section className="band" aria-labelledby="how-title">
        <h2 id="how-title">How it works</h2>
        <ol className="how">
          {STEPS.map(([step, text]) => (
            <li key={step}>
              <h3>{step}</h3>
              <p>{text}</p>
            </li>
          ))}
        </ol>
      </section>

      <section className="band" aria-labelledby="result-title">
        <h2 id="result-title">
          It stopped {count(wrong.held)} of {count(wrong.amounts)} wrong payments
        </h2>
        <p className="lead">
          The wrong payments came from {wrong.requests} customer requests and were off by {dollars(total)} in total. The
          check caught {dollars(size.dollars_wrong_and_held)} of that ({percent(Number(size.dollars_wrong_and_held), total)})
          and stopped {correct.held === 0 ? "no" : count(correct.held)} correct payments.
        </p>
        <p className="lead">
          The AI agents also made {count(notDue.amounts)} payments, worth {dollars(notDue.dollars_proposed)}, that the
          benchmark does not expect at all. My check tests the amount and not whether a payment is due, so it stopped{" "}
          {count(notDue.held)} of them. Counting these too, it caught {Math.round(100 * share.with_payments_not_due)}% of
          the wrong money.
        </p>
        <p className="lead">
          I tested it on {count(main.conversations)} saved chats from{" "}
          <a href="https://github.com/sierra-research/tau2-bench">tau2-bench</a>, a public benchmark by Sierra for
          testing AI agents with simulated customers. This result is from the check alone. My own AI agent ran
          in 10 live chats, 5 of them with the check.
        </p>
        <Effect replay={main} />
        <p className="note">
          The chats cover 77 customer requests, each answered many times by different AI models. The{" "}
          {count(correct.amounts)} correct payments are repeats of {correct.different_payments} different ones. None was stopped, and
          with {correct.different_payments} the true share could be up to{" "}
          {Math.round(100 * (correct.upper_95_by_payment ?? 1))}% (95% range). I
          built the check using these requests and kept 20 others for the final test.
        </p>
        {final && (
          <>
            <h3 className="final-test">Final test</h3>
            <p className="lead">
              I picked 20 customer requests at random, from the 74 that need four or more steps, and kept them aside until
              the check was finished. One of them needed a payment that the check covers. AI models answered it many times, and the check stopped{" "}
              {final.money_moving.wrong.held} of {final.money_moving.wrong.amounts} wrong payments and{" "}
              {final.money_moving.correct.held} of {final.money_moving.correct.amounts} correct ones. My test plan asks for
              three such requests before the check stops payments on its own. Until then, it lists them for a person.
            </p>
          </>
        )}
      </section>

      <section className="band" aria-labelledby="decision-title">
        <h2 id="decision-title">How I would launch it in a bank</h2>
        <p className="lead">
          Every bank has its own rules and records, so I would first add that bank's rules to the check. Then the staff
          would approve every interest payment, refund and card credit themselves, with the check's amount shown next to
          the AI agent's amount.
        </p>
        <p className="lead">
          For each type of payment, the staff would review at least 20 wrong and 20 correct ones, from three or more kinds
          of request. If the check catches at least half of the wrong ones and stops at most 10% of the correct ones, it
          starts stopping payments, and the staff review each stop for the first four weeks. If it crosses that 10% in any week, it goes back to staff approval.
        </p>
        <p className="code-link">
          <a href={`${repo}/blob/main/LAUNCH.md`}>Read the full launch plan</a>
        </p>
      </section>

      <section className="band" aria-labelledby="tools-title">
        <h2 id="tools-title">What I built it with</h2>
        <dl className="tools">
          {TOOLS.map(([tool, use]) => (
            <div key={tool}>
              <dt>{tool}</dt>
              <dd>{use}</dd>
            </div>
          ))}
        </dl>
        <p className="code-link">
          <a href={repo}>See the code and tests on GitHub</a>
        </p>
      </section>

      <section className="band more" aria-labelledby="more-title">
        <h2 id="more-title">More details</h2>
        {children}
        <details>
          <summary>What the check covers</summary>
          <p>
            It can test savings interest, ATM fee refunds and the credit a bank gives to a customer who keeps a card.
            That is {count(decided)} of the {count(calls)} times money moved in the chats ({percent(decided, calls)}).
            Most of the others are card payments and transfers, where the customer decides the amount.
          </p>
          <p>
            It tests the amount. Whether the customer should get the payment at all is a separate question. I tested on saved chats, so I have
            not measured what the AI agent does after a payment is stopped.
          </p>
          <p>
            Wrong payments stopped: {rules["ATM fees"].held} of {rules["ATM fees"].amounts} for ATM fees,{" "}
            {rules["savings interest"].held} of {rules["savings interest"].amounts} for savings interest and{" "}
            {rules["retention credit"].held} of {rules["retention credit"].amounts} for card credits. Most of the others
            were not stopped because one bonus rule of the bank can be read in two ways, and the check allows both amounts.
          </p>
          <p>
            Some numbers are only written in the bank's records and no money is sent, such as the most a customer can
            lose in a card dispute. The check flagged {count(figures.wrong.held)} of {count(figures.wrong.amounts)} wrong
            numbers of this type and {count(figures.correct.held)} of {count(figures.correct.amounts)} correct ones. For most dispute numbers it has no rule yet.
          </p>
        </details>
        <details>
          <summary>How big the wrong payments were</summary>
          <p>
            All the wrong payments together were off by {dollars(total)} in test money, and the check stopped{" "}
            {dollars(size.dollars_wrong_and_held)} of that. Half of them were off by{" "}
            {dollars(size.median_gap)} or less. The customer got too much {count(size.paid_too_much)} times and too
            little {count(size.paid_too_little)} times. Two customer requests gave {main.wrong_in_top_two_requests} of
            the {count(wrong.amounts)} wrong payments.
          </p>
        </details>
        <details>
          <summary>All test numbers</summary>
          <div className="tables">
            <Statement replay={main} title="First test: 77 customer requests, used while building" />
            {final && <Statement replay={final} title="Final test: 20 customer requests, kept aside" shares={false} />}
          </div>
          {final && (
            <p>
              I ran the final test only once, after the check was finished. The check could test{" "}
              {final.coverage.decided} of the {final.coverage["money-moving calls"]} times money moved. Most of the others
              were transfers between accounts.
            </p>
          )}
        </details>
        <details>
          <summary>Wrong payments by AI model</summary>
          <ByModel replay={main} />
        </details>
      </section>
    </>
  );
}
