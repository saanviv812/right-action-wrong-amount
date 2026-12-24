import { useEffect, useState } from "react";
import { Findings } from "./Findings";
import { count, dollars, modelName } from "./format";
import { outcomeOf } from "./outcome";
import { Sheet } from "./Sheet";
import type { Case, Results } from "./types";

const REPO = "https://github.com/saanviv812/right-action-wrong-amount";

async function load<T>(name: string): Promise<T> {
  const reply = await fetch(`${import.meta.env.BASE_URL}results/${name}.json`);
  if (!reply.ok) throw new Error(`${name}.json: ${reply.status}`);
  return reply.json();
}

function CaseList({ cases, chosen, choose }: { cases: Case[]; chosen: string; choose: (id: string) => void }) {
  return (
    <nav className="cases" aria-label="Published test cases">
      <h2>Open another case</h2>
      <ul>
        {cases.map((c) => {
          const outcome = outcomeOf(c);
          return (
            <li key={c.id}>
              <button aria-current={c.id === chosen} onClick={() => choose(c.id)}>
                <span className="case-rule">{c.rule[0].toUpperCase() + c.rule.slice(1)}</span>
                <span className="case-model">{modelName(c.run)}</span>
                <span className="case-amount">{dollars(c.agent)}</span>
                <span className={`case-outcome ${outcome.mistake ? "mistake" : outcome.held ? "held" : ""}`}>{outcome.short}</span>
              </button>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}

export function App() {
  const [data, setData] = useState<{ cases: Case[]; results: Results }>();
  const [failed, setFailed] = useState(false);
  const [chosen, setChosen] = useState(() => location.hash.slice(1));

  const fetchAll = () => {
    setFailed(false);
    Promise.all([load<Case[]>("cases"), load<Results>("results")])
      .then(([cases, results]) => setData({ cases, results }))
      .catch(() => setFailed(true));
  };
  useEffect(fetchAll, []);
  useEffect(() => {
    const follow = () => setChosen(location.hash.slice(1));
    addEventListener("hashchange", follow);
    return () => removeEventListener("hashchange", follow);
  }, []);

  if (failed) {
    return (
      <main className="message-page">
        <h1>Right action, wrong amount</h1>
        <p>The saved results did not load. Check the connection and try again.</p>
        <button className="text-button" onClick={fetchAll}>
          Load the results again
        </button>
      </main>
    );
  }
  if (!data) {
    return (
      <main className="message-page" aria-busy="true">
        <h1>Right action, wrong amount</h1>
        <p>Loading the saved results.</p>
      </main>
    );
  }

  const { wrong, correct } = data.results.open.money_moving;
  const final = data.results.sealed?.money_moving;
  const current = data.cases.find((c) => c.id === chosen) ?? data.cases[0];
  const choose = (id: string) => {
    location.hash = id;
    document.getElementById("sheet")?.scrollIntoView({ block: "start" });
  };

  return (
    <>
      <main>
        <header>
          <h1>Right action, wrong amount</h1>
          <p>
            In published tests at a made-up bank, AI agents chose the right credit{" "}
            {count(wrong.amounts + correct.amounts)} times and entered the wrong amount in {count(wrong.amounts)} of
            them. This check works the amount out again before the money moves. On the requests used to build it, it
            stops {count(wrong.held)} of the {count(wrong.amounts)} and{" "}
            {correct.held === 0 ? "none" : count(correct.held)} of the correct ones.
          </p>
          {final && (
            <p>
              <strong>Decision: log first.</strong> On 20 requests kept locked until the end, it stopped{" "}
              {final.wrong.held} of {final.wrong.amounts} wrong credits and {final.correct.held} of{" "}
              {final.correct.amounts} correct ones. They are all the same payment, so a person should review what it
              holds before it may block anything.
            </p>
          )}
        </header>
        <div id="sheet">
          <Sheet c={current} />
        </div>
        <CaseList cases={data.cases} chosen={current.id} choose={choose} />
        <Findings results={data.results} />
      </main>
      <footer>
        <p>
          Built by Saanvi Varma. <a href={REPO}>Code, tests and every number's source</a>. Requests, policies and chats
          come from <a href="https://github.com/sierra-research/tau2-bench">tau2-bench</a> by Sierra Research (MIT
          licence).
        </p>
      </footer>
    </>
  );
}
