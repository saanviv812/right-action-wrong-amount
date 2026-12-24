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
          <th scope="col">Credits the agents entered</th>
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
          <th scope="row">held by the check</th>
          <td>{count(wrong.held)}</td>
          <td>{share(wrong.held, wrong.amounts)}</td>
        </tr>
        {twoWays > 0 && (
          <tr>
            <th scope="row">let through, because the policy can be read in two ways</th>
            <td>{count(twoWays)}</td>
            <td>{share(twoWays, wrong.amounts)}</td>
          </tr>
        )}
        {passed.other > 0 && (
          <tr>
            <th scope="row">let through for another reason</th>
            <td>{count(passed.other)}</td>
            <td>{share(passed.other, wrong.amounts)}</td>
          </tr>
        )}
        {wrong.not_covered > 0 && (
          <tr>
            <th scope="row">no rule for the label the agent used</th>
            <td>{count(wrong.not_covered)}</td>
            <td>{share(wrong.not_covered, wrong.amounts)}</td>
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
          <td>{share(correct.held, correct.amounts)}</td>
        </tr>
        <tr className="group">
          <th scope="row">Credit the correct solution does not have ({dollars(noMatch.dollars_proposed)})</th>
          <td>{count(noMatch.amounts)}</td>
          <td />
        </tr>
        <tr>
          <th scope="row">held by the check</th>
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
        <h3>All {rows.length} models with 20 or more credits entered some wrong amounts</h3>
        <p>
          Share of right credits with a wrong amount, on the requests used while building. They come from{" "}
          {replay.money_moving.wrong.requests} requests, so this is not a ranking of models.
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

export function Findings({ results }: { results: Results }) {
  const main = results.open;
  const final = results.sealed;
  const rules = main.wrong_by_rule;
  const figures = main.recorded_figures;
  const size = main.money_moving.size_of_errors;
  const total = Number(size.dollars_too_much) + Number(size.dollars_too_little);
  const { "money-moving calls": calls, decided } = main.coverage;
  return (
    <section className="findings" aria-labelledby="findings-title">
      <h2 id="findings-title">Across {count(main.conversations)} published chats</h2>
      <div className="finding-text">
        <p>
          The check was run over saved chats from {main.runs} published agent runs, so what an agent does after a hold
          was not measured. In test dollars, the wrong credits add up to {dollars(total)} of error, and{" "}
          {dollars(size.dollars_wrong_and_held)} of that was held. Half of the errors are {dollars(size.median_gap)} or
          less, and two requests supply {main.wrong_in_top_two_requests} of the {main.money_moving.wrong.amounts}.{" "}
          {count(size.paid_too_much)} credits paid the customer too much and {count(size.paid_too_little)} paid too
          little.
        </p>
      </div>
      <div className="side">
      <Statement replay={main} title="77 open requests, used while building the rules" />
      {final && (
        <div className="limits">
          <Statement replay={final} title="Final test: 20 requests kept locked while building" shares={false} />
          <p>
            In {count(final.conversations)} more chats, all of the wrong and correct credits are the same payment,
            entered by different agents. The test plan asked for at least three requests before the check may block payments. The check could decide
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
      </div>
      <div className="side">
        <ByModel replay={results.open} />
      <div className="limits">
        <h3>What the check covers</h3>
        <p>
          Savings interest, ATM fee refunds and card retention credits. That is {count(decided)} of the {count(calls)}{" "}
          calls that moved money ({percent(decided, calls)}). The others are mostly card payments and transfers, where
          the customer chooses the amount. The check tests the amount. It does not decide whether a credit is due.
        </p>
        <p>
          Wrong amounts held, by rule: ATM fees {rules["ATM fees"].held} of {rules["ATM fees"].amounts}, savings interest{" "}
          {rules["savings interest"].held} of {rules["savings interest"].amounts}, retention credits{" "}
          {rules["retention credit"].held} of {rules["retention credit"].amounts}.
        </p>
        <p>
          The credits come from {main.money_moving.wrong.requests} customer requests that many runs repeat. Counted by
          different payment, {main.money_moving.correct.held} of {main.money_moving.correct.different_payments} correct
          ones were held, so the true rate could be as high as{" "}
          {Math.round(100 * (main.money_moving.correct.upper_95_by_payment ?? 1))}%.
        </p>
        <p>
          Two figures that are only recorded, and move no money, are counted apart: the check held{" "}
          {count(figures.wrong.held)} of {count(figures.wrong.amounts)} wrong ones and {count(figures.correct.held)} of{" "}
          {count(figures.correct.amounts)} correct ones. Most of the rest are dispute figures without a rule.
        </p>
      </div>
      </div>
    </section>
  );
}
