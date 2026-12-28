import { Chat } from "./Chat";
import { dollars, modelName } from "./format";
import { outcomeOf } from "./outcome";
import { Cheque, Desk, Lines, Slip, Stamp } from "./Paper";
import { STORIES } from "./stories";
import type { Case } from "./types";

/** One saved payment: the AI agent's amount on a cheque, and the amount calculated by the check on a slip. */
export function Demo({ c }: { c: Case }) {
  const story = STORIES[c.id];
  const { stopped, stamp, reason } = outcomeOf(c);
  const two = c.allowed.length > 1;
  return (
    <article className="demo" id="payment" aria-label={`${story.name}, ${dollars(c.agent)}`}>
      <h2 className="sr-only">One payment from the test</h2>
      <p className="asked">
        <span>A customer writes</span> “{story.quote}”
      </p>
      <Desk key={c.id}>
        <Cheque title="AI agent wants to pay">
          <p className={stopped ? "amount wrong" : "amount"}>{dollars(c.agent)}</p>
          <p className="said">{story.payment}</p>
          <Stamp stopped={stopped} word={stamp} reason={reason} />
        </Cheque>
        <Slip title={two ? "My check allows" : "My check calculates"}>
          <p className={two ? "amount two" : "amount"}>{c.allowed.map(dollars).join(" or ")}</p>
          <Lines lines={story.slip.map(([label, value]) => [label, value(c)])} />
        </Slip>
      </Desk>
      <p className="why" role="status">{story.why}</p>
      <p className="note saved">This chat was saved earlier, and I ran my check on it afterwards.</p>
      <Proof c={c} />
    </article>
  );
}

/** Parts of the published chat, the full sum and the bank's own words, for a reader who wants to check the case. */
function Proof({ c }: { c: Case }) {
  return (
    <details key={c.id}>
      <summary>See the chat, the full calculation and the bank's rule</summary>
      <div className="sides">
        <Chat messages={c.chat} />
        <section aria-labelledby="sum-title">
          <h3 id="sum-title">Full calculation</h3>
          <table className="working">
            <tbody>
              {c.working.map((line) => (
                <tr key={line.label}>
                  <th scope="row">{line.label === "Card group in the policy" ? "Type of card" : line.label}</th>
                  <td>{line.value === "entry" ? "entry-level" : line.value}</td>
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
              matches the interest already paid in the accounts and the benchmark's own answers. A real bank would use its own
              method. In the chat, APY means Annual Percentage Yield, the yearly rate with compounding included.
            </p>
          )}
          {c.rule === "ATM fees" && (
            <p className="note">In this chat, the AI agent refunded three accounts. The payment above is for the Light Green Account.</p>
          )}
          <h3>Rule from the bank's documents</h3>
          {c.policy.map((p) => (
            <blockquote key={p.title + p.text}>
              <p>{p.text.replace(/^\|\s*|\s*\|$/g, "").replace(/\s*\|\s*/g, ": ")}</p>
              <cite>{p.title}</cite>
            </blockquote>
          ))}
          <p className="note">
            Request {c.request.replace("task_", "")}, answered by {modelName(c.run)}, attempt {c.try}. The cheque and the slip are
            drawings. The amounts, the request and the calculation come from the published test. The chat was recorded without my check, so
            there the AI agent's amount went through.
          </p>
        </section>
      </div>
    </details>
  );
}
