import { count, dollars, modelName, percent } from "./format";
import type { Replay, Results } from "./types";

function Statement({ replay, title }: { replay: Replay; title: string }) {
  const { wrong, correct, wrong_but_allowed: passed } = replay.money_moving;
  const twoWays = passed.policy_has_two_readings;
  return (
    <table className="statement">
      <caption>{title}</caption>
      <thead>
        <tr>
          <th scope="col">Credits the agents entered</th>
          <th scope="col">Count</th>
          <th scope="col">Share</th>
        </tr>
      </thead>
      <tbody>
        <tr className="group">
          <th scope="row">Wrong amount</th>
          <td>{count(wrong.amounts)}</td>
          <td />
        </tr>
        <tr className="main-line">
          <th scope="row">held by the check</th>
          <td>{count(wrong.held)}</td>
          <td>{percent(wrong.held, wrong.amounts)}</td>
        </tr>
        {twoWays > 0 && (
          <tr>
            <th scope="row">let through, because the policy can be read in two ways</th>
            <td>{count(twoWays)}</td>
            <td>{percent(twoWays, wrong.amounts)}</td>
          </tr>
        )}
        {passed.other > 0 && (
          <tr>
            <th scope="row">let through for another reason</th>
            <td>{count(passed.other)}</td>
            <td>{percent(passed.other, wrong.amounts)}</td>
          </tr>
        )}
        {wrong.not_covered > 0 && (
          <tr>
            <th scope="row">no rule for the label the agent used</th>
            <td>{count(wrong.not_covered)}</td>
            <td>{percent(wrong.not_covered, wrong.amounts)}</td>
          </tr>
        )}
        <tr className="group">
          <th scope="row">Correct amount</th>
          <td>{count(correct.amounts)}</td>
          <td />
        </tr>
        <tr className="main-line">
          <th scope="row">held by mistake</th>
          <td>{count(correct.held)}</td>
          <td>{percent(correct.held, correct.amounts)}</td>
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
        <h3>Every model entered some wrong amounts</h3>
        <p>Share of matched credits with a wrong amount. Models with at least 20 such credits.</p>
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

export function Findings({ results }: { results: Results }) {
  const main = results.open;
  const final = results.sealed;
  const size = main.money_moving.size_of_errors;
  const total = Number(size.dollars_too_much) + Number(size.dollars_too_little);
  const { "money-moving calls": calls, decided } = main.coverage;
  return (
    <section className="findings" aria-labelledby="findings-title">
      <h2 id="findings-title">Across {count(main.conversations)} published chats</h2>
      <div className="finding-text">
        <p>
          The check was run over saved chats from {main.runs} published agent runs. The wrong credits add up to{" "}
          {dollars(total)} of error, and {dollars(size.dollars_wrong_and_held)} of that was held.{" "}
          {count(size.paid_too_much)} credits paid the customer too much and {count(size.paid_too_little)} paid too
          little.
        </p>
      </div>
      <div className="side">
      <Statement replay={main} title="77 open requests, used while building the rules" />
      {final && (
        <div className="limits">
          <Statement replay={final} title="Final test: 20 requests kept locked while building" />
          <p>
            These credits come from {count(final.conversations)} more chats, and all of them from{" "}
            {final.money_moving.wrong.requests === 1 ? "one" : final.money_moving.wrong.requests} of the 20 requests.
            The test plan asked for at least three requests before the check may block payments. The check could decide
            on {final.coverage.decided} of {final.coverage["money-moving calls"]} calls that moved money. Most of the
            others are transfers between accounts.
          </p>
          {final.verdict_money_moving === "log only" && (
            <p>
              <strong>So the plan's answer is to log first:</strong> record what the check would hold, and let a person
              review it, until more kinds of requests have been seen.
            </p>
          )}
        </div>
      )}
      <div className="limits">
        <h3>What the check covers</h3>
        <p>
          Savings interest, ATM fee refunds and card retention credits. That is {count(decided)} of the {count(calls)}{" "}
          calls that moved money ({percent(decided, calls)}). The others are mostly card payments and transfers, where
          the customer chooses the amount.
        </p>
        <p>
          The matched credits come from {main.money_moving.wrong.requests} customer requests that many runs repeat. The
          correct ones are {main.money_moving.correct.different_payments} different payments.
        </p>
      </div>
      </div>
      <ByModel replay={results.open} />
    </section>
  );
}
