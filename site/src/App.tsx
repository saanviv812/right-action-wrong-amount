import { useEffect, useRef, useState } from "react";
import { Demo, Proof } from "./Demo";
import { Findings } from "./Findings";
import { dollars } from "./format";
import { outcomeOf } from "./outcome";
import { STORIES } from "./stories";
import type { Case, Results } from "./types";

const REPO = "https://github.com/saanviv812/right-action-wrong-amount";

async function load<T>(name: string): Promise<T> {
  const reply = await fetch(`${import.meta.env.BASE_URL}results/${name}.json`);
  if (!reply.ok) throw new Error(`${name}.json: ${reply.status}`);
  return reply.json();
}

function CaseList({ cases, chosen, choose }: { cases: Case[]; chosen: string; choose: (id: string) => void }) {
  return (
    <nav className="cases" aria-labelledby="cases-title">
      <h2 id="cases-title">See other payments</h2>
      <ul>
        {cases.map((c) => {
          const outcome = outcomeOf(c);
          return (
            <li key={c.id}>
              <button aria-current={c.id === chosen} onClick={() => choose(c.id)}>
                <span>{STORIES[c.id].name}</span>
                <strong className={outcome.wrong ? "wrong" : undefined}>{dollars(c.agent)}</strong>
                <span>{outcome.short}</span>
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
  const demo = useRef<HTMLDivElement>(null);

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

  const current = data?.cases.find((c) => c.id === chosen) ?? data?.cases[0];
  const choose = (id: string) => {
    location.hash = id;
    // On a phone the cheque can be above the screen when a case is chosen.
    if (demo.current && demo.current.getBoundingClientRect().top < 0) demo.current.scrollIntoView({ block: "start" });
  };

  return (
    <>
      <div className="opening-page">
        <header className="top">
          <p>Saanvi Varma</p>
          <a href={REPO}>See the code</a>
        </header>
        <main className="opening">
          <div className="intro">
            <h1>
              <span>AI agents can pay bank customers the wrong amount.</span> <span>I built a check to stop that.</span>
            </h1>
          </div>
          <div className="demo-place" ref={demo}>
            {current && <Demo c={current} />}
            {!data && !failed && <p className="waiting">Loading the payments.</p>}
            {failed && (
              <div className="waiting">
                <p>The payments did not load. Please check your internet and try again.</p>
                <button onClick={fetchAll}>Try again</button>
              </div>
            )}
          </div>
          {data && current && <CaseList cases={data.cases} chosen={current.id} choose={choose} />}
        </main>
      </div>
      {data && current && (
        <Findings results={data.results} repo={REPO}>
          <Proof c={current} />
        </Findings>
      )}
      {(data || failed) && (
        <footer className="band">
          <p>
            Built by Saanvi Varma. <a href={REPO}>The code, the tests and the source of every number</a> are on GitHub.
          </p>
          <p>
            Data: <a href="https://github.com/sierra-research/tau2-bench">tau2-bench</a>, a public benchmark by Sierra
            Research (MIT licence). The bank in it, Rho-Bank, is simulated.
          </p>
        </footer>
      )}
    </>
  );
}
