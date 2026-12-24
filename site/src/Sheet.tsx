import { Chat } from "./Chat";
import { dollars, modelName } from "./format";
import { outcomeOf } from "./outcome";
import type { Case } from "./types";

/** One character per column, lined up from the right, so the digits can be compared. */
function Digits({ value, other, width }: { value: string; other: string; width: number }) {
  if (value === "No limit") return <span className="words">{value}</span>;
  const [mine, theirs] = [value.padStart(width), other.padStart(width)];
  return (
    <span className="digits" aria-hidden="true">
      {[...mine].map((character, i) => (
        <span key={i} className={/[.,]/.test(character) ? "point" : character !== theirs[i] && /\d/.test(character) ? "differs" : undefined}>
          {character}
        </span>
      ))}
    </span>
  );
}

function Amounts({ c }: { c: Case }) {
  const outcome = outcomeOf(c);
  const agent = dollars(c.agent);
  // When two amounts are accepted, show the benchmark's own answer first.
  const code = [...c.allowed].sort((a, b) => Number(c.correct.includes(b)) - Number(c.correct.includes(a))).map(dollars);
  const width = Math.max(agent.length, code[0].length);
  return (
    <div className={`amounts ${outcome.held ? "is-held" : ""}`}>
      <dl>
        <div>
          <dt>Agent entered</dt>
          <dd>
            <Digits value={agent} other={code[0]} width={width} />
            <span className="sr-only">{agent}</span>
          </dd>
        </div>
        <div className="recalculated">
          <dt>Code works out</dt>
          <dd>
            <Digits value={code[0]} other={agent} width={width} />
            {code[0] !== "No limit" && <span className="sr-only">{code[0]}</span>}
            {code[1] && <span className="also">or {code[1]}</span>}
          </dd>
        </div>
      </dl>
      <div className="stamp" role="status">
        <strong>{outcome.stamp}</strong>
        <p>{outcome.detail}</p>
      </div>
    </div>
  );
}

export function Sheet({ c }: { c: Case }) {
  return (
    <article className="sheet" aria-label={`Request ${c.request.replace("task_", "")}, ${modelName(c.run)}`}>
      <Amounts key={c.id} c={c} />
      <div className="sides">
        <Chat key={c.id} messages={c.chat} />
        <section className="working" aria-labelledby="working-title">
          <h2 id="working-title">How the code gets there</h2>
          <table>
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
                <th scope="row">Code works out</th>
                <td>{c.allowed.map(dollars).join(" or ")}</td>
              </tr>
            </tfoot>
          </table>
          {c.rule === "savings interest" && (
            <p className="note">
              The policy does not say how a month is counted. One twelfth of the yearly rate matches the interest
              already posted in the accounts. A real bank would use its own method.
            </p>
          )}
          <h3>From the bank's policy</h3>
          {c.policy.map((p) => (
            <blockquote key={p.title + p.text}>
              <p>{p.text.replace(/^\|\s*|\s*\|$/g, "").replace(/\s*\|\s*/g, ": ")}</p>
              <cite>{p.title}</cite>
            </blockquote>
          ))}
        </section>
      </div>
      <p className="source">
        Request {c.request.replace("task_", "")}, answered by {modelName(c.run)}, attempt {c.try}. Rho-Bank is the
        benchmark's made-up bank.
      </p>
    </article>
  );
}
