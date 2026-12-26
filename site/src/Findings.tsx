import type { ReactNode } from "react";
import { count, dollars, modelName, percent } from "./format";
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
          <th scope="col">What the AI agents entered</th>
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
        <tr className="main-line">
          <th scope="row">stopped by the check</th>
          <td>{count(wrong.held)}</td>
          <td>{share(wrong.held, wrong.amounts)}</td>
        </tr>
        {twoWays > 0 && (
          <tr>
            <th scope="row">missed, as the policy can be read in two ways</th>
            <td>{count(twoWays)}</td>
            <td>{share(twoWays, wrong.amounts)}</td>
          </tr>
        )}
        {passed.other > 0 && (
          <tr>
            <th scope="row">missed for another reason</th>
            <td>{count(passed.other)}</td>
            <td>{share(passed.other, wrong.amounts)}</td>
          </tr>
        )}
        {wrong.not_covered > 0 && (
          <tr>
            <th scope="row">missed, as there is no rule for the label used</th>
            <td>{count(wrong.not_covered)}</td>
            <td>{share(wrong.not_covered, wrong.amounts)}</td>
          </tr>
        )}
        <tr className="group">
          <th scope="row">Right amount</th>
          <td>{count(correct.amounts)}</td>
          <td />
        </tr>
        <tr className="main-line">
          <th scope="row">stopped by mistake</th>
          <td>{count(correct.held)}</td>
          <td>{share(correct.held, correct.amounts)}</td>
        </tr>
        <tr className="group">
          <th scope="row">Payment that the right answer does not have ({dollars(noMatch.dollars_proposed)})</th>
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
        <h3>All {rows.length} AI models got some amounts wrong</h3>
        <p>
          How often each one gave a customer the wrong amount. Only models with 20 or more payments are shown.
          The payments come from {replay.money_moving.wrong.requests} customer requests, so please do not read this as a
          ranking.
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
    { label: "Wrong amounts without the check", value: wrong.amounts, of: "", kind: "wrong" },
    { label: "Wrong amounts with the check", value: wrong.amounts - wrong.held, of: "", kind: "wrong" },
    { label: "Right amounts stopped", value: correct.held, of: ` of ${count(correct.amounts)}`, kind: "" },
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

export function Findings({ results, children }: { results: Results; children: ReactNode }) {
  const main = results.open;
  const final = results.sealed;
  const { wrong, correct, size_of_errors: size } = main.money_moving;
  const rules = main.wrong_by_rule;
  const figures = main.recorded_figures;
  const total = Number(size.dollars_too_much) + Number(size.dollars_too_little);
  const { "money-moving calls": calls, decided } = main.coverage;
  return (
    <>
      <section className="band" aria-labelledby="result-title">
        <h2 id="result-title">
          The check catches {count(wrong.held)} of {count(wrong.amounts)} wrong amounts
        </h2>
        <p className="lead">
          Out of {count(wrong.amounts + correct.amounts)} payments that customers were due, in saved test chats.
        </p>
        <Effect replay={main} />
        <p className="note">
          I built the check on these same chats. Many payments repeat, and only {correct.different_payments} right ones
          are different. So it could still stop up to {Math.round(100 * (correct.upper_95_by_payment ?? 1))}% of right
          payments.
        </p>
      </section>

      <section className="band" aria-labelledby="why-title">
        <h2 id="why-title">Comparing is easy. Finding the right amount is not.</h2>
        <p className="lead">
          The check reads the account, picks the bank's rule and does the sum on its own. No AI is used here, and the AI
          agent cannot skip it.
        </p>
      </section>

      {final && (
        <section className="band" aria-labelledby="decision-title">
          <h2 id="decision-title">I would launch it in watch mode first</h2>
          <p className="lead">
            It only notes what it would stop, and a person at the bank reviews the list.
          </p>
          <p className="lead">
            In the final test it stopped {final.money_moving.wrong.held} of {final.money_moving.wrong.amounts} wrong
            amounts and {final.money_moving.correct.held === 0 ? "none" : final.money_moving.correct.held} of the{" "}
            {final.money_moving.correct.amounts} right ones. But all were for one customer request. I want to see it work
            on three before it stops real payments.
          </p>
        </section>
      )}

      <section className="band more" aria-labelledby="more-title">
        <h2 id="more-title">More details</h2>
        {children}
        <details>
          <summary>How the check works</summary>
          <dl className="how">
          <div>
            <dt>The AI agent asks to pay</dt>
            <dd>It talks to the customer, finds the problem and enters an amount.</dd>
          </div>
          <div>
            <dt>Code does the sum again</dt>
            <dd>
              It reads the balance, the fees and the bank's written rules. There is no AI in this step, so the same
              facts always give the same amount.
            </dd>
          </div>
          <div>
            <dt>The two amounts are compared</dt>
            <dd>
              If they match, the money goes out. If they do not, nothing is paid and the AI agent is asked to look at
              the rules and records again.
            </dd>
          </div>
        </dl>
        </details>
        <details>
          <summary>What the check covers, and what it does not</summary>
          <p>
            It covers savings interest, ATM fee refunds and credits for keeping a card. That is {count(decided)} of the{" "}
            {count(calls)} times money moved ({percent(decided, calls)}). Most of the others are card payments and
            transfers, where the customer decides the amount.
          </p>
          <p>
            It checks only the amount. It does not check whether the customer should get the payment at all. The test
            used saved chats, so I did not measure what an AI agent does after a payment is stopped.
          </p>
          <p>
            Wrong amounts caught: {rules["ATM fees"].held} of {rules["ATM fees"].amounts} for ATM fees,{" "}
            {rules["savings interest"].held} of {rules["savings interest"].amounts} for savings interest and{" "}
            {rules["retention credit"].held} of {rules["retention credit"].amounts} for card credits. For most of the
            misses, the bank's policy can be read in two ways, and the check accepts both.
          </p>
          <p>
            Some figures, like the most a customer can lose in a card dispute, are only written in the records and move
            no money. I count them apart. Here the check stopped {count(figures.wrong.held)} of{" "}
            {count(figures.wrong.amounts)} wrong ones, and it also stopped {count(figures.correct.held)} of{" "}
            {count(figures.correct.amounts)} right ones by mistake. Most of the wrong ones it missed are dispute
            figures, which it has no rule for.
          </p>
        </details>
        <details>
          <summary>How big the mistakes are</summary>
          <p>
            The wrong amounts add up to {dollars(total)} of error in test dollars, and the check stopped{" "}
            {dollars(size.dollars_wrong_and_held)} of it. Most mistakes are small: half are {dollars(size.median_gap)} or
            less. {count(size.paid_too_much)} times the customer got too much, and {count(size.paid_too_little)} times
            too little. Two customer requests account for {main.wrong_in_top_two_requests} of the{" "}
            {count(wrong.amounts)}.
          </p>
        </details>
        <details>
          <summary>All the counts</summary>
          <div className="tables">
            <Statement replay={main} title="77 requests used to build the check" />
            {final && <Statement replay={final} title="Final test: 20 locked requests" shares={false} />}
          </div>
          {final && (
            <p>
              For the final test, 20 customer requests were kept locked until the check was finished, and it was run
              once. The check could decide on {final.coverage.decided} of the{" "}
              {final.coverage["money-moving calls"]} times money moved. Most of the others are transfers between
              accounts.
            </p>
          )}
        </details>
        <details>
          <summary>How each AI model did</summary>
          <ByModel replay={main} />
        </details>
      </section>
    </>
  );
}
