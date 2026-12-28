import { Chat } from "./Chat";
import { dollars, modelName } from "./format";
import { outcomeOf } from "./outcome";
import { Rosette } from "./Rosette";
import { STORIES } from "./stories";
import type { Case } from "./types";

/** The amount the AI agent chose, drawn as a cheque with the check's decision stamped on it. */
function Cheque({ c }: { c: Case }) {
  const story = STORIES[c.id];
  const outcome = outcomeOf(c);
  return (
    <section className="cheque" aria-labelledby="cheque-title">
      <Rosette />
      <h2 id="cheque-title">AI agent wants to pay</h2>
      <p className={outcome.wrong ? "amount wrong" : "amount"}>{dollars(c.agent)}</p>
      <dl>
        <div>
          <dt>Customer said</dt>
          <dd>“{story.quote}”</dd>
        </div>
      </dl>
      <div className={outcome.held ? "stamp held" : "stamp"} role="status">
        <strong>{outcome.stamp}</strong>
        <span>{outcome.reason}</span>
      </div>
    </section>
  );
}

/** The same amount worked out by code, printed like the slip from a bank's adding machine. */
function Slip({ c }: { c: Case }) {
  return (
    <section className="slip" aria-labelledby="slip-title">
      <h2 id="slip-title">{c.allowed.length > 1 ? "Correct in the benchmark" : "Correct amount"}</h2>
      <p className="amount">{dollars(c.correct[0])}</p>
      <dl>
        {STORIES[c.id].slip.map(([label, value]) => (
          <div key={label}>
            <dt>{label}</dt>
            <dd>{value(c)}</dd>
          </div>
        ))}
      </dl>
    </section>
  );
}

export function Demo({ c }: { c: Case }) {
  const story = STORIES[c.id];
  return (
    <article className="demo" aria-label={story.name}>
      <div className="desk" key={c.id}>
        <Cheque c={c} />
        <Slip c={c} />
      </div>
      <p className="why">{story.why}</p>
      <p className="note">From a saved chat in tau2-bench, a public benchmark with simulated bank customers. The stamp shows what my check does with this payment.</p>
    </article>
  );
}

/** The published chat, the full sum and the bank's own words, for a reader who wants to check the case. */
export function Proof({ c }: { c: Case }) {
  return (
    <details key={c.id}>
      <summary>Full chat, calculation and bank rule for the payment shown above</summary>
      <div className="sides">
        <Chat messages={c.chat} />
        <section aria-labelledby="sum-title">
          <h3 id="sum-title">Full calculation</h3>
          <table className="working">
            <tbody>
              {c.working.map((line) => (
                <tr key={line.label}>
                  <th scope="row">{line.label}</th>
                  <td>{line.value}</td>
                </tr>
              ))}
            </tbody>
            <tfoot>
              <tr>
                <th scope="row">{c.allowed.length > 1 ? "Amounts the check allows" : "Correct amount by the check"}</th>
                <td>{c.allowed.map(dollars).join(" or ")}</td>
              </tr>
            </tfoot>
          </table>
          {c.rule === "savings interest" && (
            <p className="note">
              The bank's rules say that interest is added daily. I used one twelfth of the yearly rate for a month, because it
              matches the interest already paid in the accounts and the benchmark's own answers. A real bank would use its own method. In the chat, APY means Annual Percentage Yield, the yearly rate with compounding included.
            </p>
          )}
          {c.rule === "ATM fees" && (
            <p className="note">
              In this chat, the AI agent refunded three accounts. The payment above is for the Light Green Account.
            </p>
          )}
          <h3>Rule from the bank's documents</h3>
          {c.policy.map((p) => (
            <blockquote key={p.title + p.text}>
              <p>{p.text.replace(/^\|\s*|\s*\|$/g, "").replace(/\s*\|\s*/g, ": ")}</p>
              <cite>{p.title}</cite>
            </blockquote>
          ))}
          <p className="note">
            Request {c.request.replace("task_", "")}, answered by {modelName(c.run)}, attempt {c.try}. The two cards at the top are drawings. The amounts, the request and the sum come from the published test. The chat was recorded without my check, so there the AI agent's amount went through.
          </p>
        </section>
      </div>
    </details>
  );
}
