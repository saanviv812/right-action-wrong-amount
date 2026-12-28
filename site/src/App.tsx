import { useEffect, useState } from "react";
import { Demo } from "./Demo";
import { Findings, HowItWorks } from "./Findings";
import { dollars } from "./format";
import { STORIES } from "./stories";
import { Try } from "./Try";
import type { Case, Results } from "./types";

const REPO = "https://github.com/saanviv812/right-action-wrong-amount";

async function load<T>(name: string): Promise<T> {
  const reply = await fetch(`${import.meta.env.BASE_URL}results/${name}.json`);
  if (!reply.ok) throw new Error(`${name}.json: ${reply.status}`);
  return reply.json();
}

/** The saved payment named in the address. Other links on the page, such as #try, do not change it. */
const inAddress = () => (location.hash.startsWith("#task_") ? location.hash.slice(1) : "");

/** The list is below the payment, so on a phone the page moves back up to the one that was picked. */
function choose(id: string) {
  history.replaceState(null, "", `#${id}`);
  dispatchEvent(new HashChangeEvent("hashchange"));
  document.getElementById("payment")?.scrollIntoView({ block: "nearest" });
}

function CaseList({ cases, chosen }: { cases: Case[]; chosen: string }) {
  return (
    <nav className="chips cases" aria-label="Payments from the test">
      {cases.map((c) => (
        <button key={c.id} aria-current={c.id === chosen} onClick={() => choose(c.id)}>
          <strong>{dollars(c.agent)}</strong> <span>{STORIES[c.id].short}</span>
        </button>
      ))}
    </nav>
  );
}

export function App() {
  const [data, setData] = useState<{ cases: Case[]; results: Results }>();
  const [failed, setFailed] = useState(false);
  const [chosen, setChosen] = useState(inAddress);

  const fetchAll = () => {
    setFailed(false);
    Promise.all([load<Case[]>("cases"), load<Results>("results")])
      .then(([cases, results]) => setData({ cases, results }))
      .catch(() => setFailed(true));
  };
  useEffect(fetchAll, []);
  useEffect(() => {
    const follow = () => inAddress() && setChosen(inAddress());
    addEventListener("hashchange", follow);
    return () => removeEventListener("hashchange", follow);
  }, []);

  const current = data?.cases.find((c) => c.id === chosen) ?? data?.cases[0];

  return (
    <>
      <header className="top">
        <div className="wrap">
          <p>Saanvi Varma</p>
          <nav aria-label="Page">
            <a href="#how" className="wide">How it works</a>
            <a href="#try">Try it</a>
            <a href="#result" className="wide">Result</a>
            <a href={REPO}>Code</a>
          </nav>
        </div>
      </header>
      <main>
        <section className="tile hero">
          <div className="wrap">
            <h1>
              <span>A bank's AI agent can pay the wrong amount.</span> <span>I built a check that stops it.</span>
            </h1>
            <p className="lead">
              An AI agent is a chatbot that can also do things, such as send a refund. This one is from a public test with a
              simulated bank.
            </p>
            {data && current && (
              <>
                <Demo c={current} />
                <p className="others">See other payments from the test</p>
                <CaseList cases={data.cases} chosen={current.id} />
              </>
            )}
            {!data && !failed && <p className="loading">Loading the payments.</p>}
            {failed && (
              <div className="loading">
                <p>The saved payments did not load. Please check your internet and try again.</p>
                <button className="send" onClick={fetchAll}>Try again</button>
              </div>
            )}
          </div>
        </section>

        <section className="tile" id="why" aria-labelledby="why-title">
          <div className="wrap">
            <h2 id="why-title">Why this, and why now</h2>
            <div className="story">
              <p>
                I found this problem in saved chats from a public test for bank support. Its{" "}
                <a href="https://arxiv.org/abs/2603.04370">paper</a> says that AI agents struggle “to reason accurately over complex
                internal policies”. The customer above is from one of those chats.
              </p>
              <p>
                Now companies are starting to let AI agents send money. J.P. Morgan Payments{" "}
                <a href="https://www.jpmorgan.com/payments/newsroom/ai-agent-controls-payments">wrote in September 2026</a>: “When
                agents can move money, authority cannot remain in the prompt.” So I check the exact amount in code, before it is sent.
              </p>
            </div>
          </div>
        </section>

        <HowItWorks />

        <section className="tile" id="try" aria-labelledby="try-title">
          <div className="wrap">
            <h2 id="try-title">Try to get a wrong payment past my check</h2>
            <p className="lead">You are the AI agent now. Send a payment and see what my check does.</p>
            <Try />
          </div>
        </section>

        {data && <Findings results={data.results} repo={REPO} />}
      </main>
      <footer className="tile soft">
        <div className="wrap">
          <p>
            Built by Saanvi Varma. <a href={REPO}>The code, the tests and the source of every number</a> are on GitHub.
          </p>
          <p>
            Data: <a href="https://github.com/sierra-research/tau2-bench">tau2-bench</a>, a public benchmark by Sierra Research
            (MIT licence). The bank in it, Rho-Bank, and its customers are simulated.
          </p>
        </div>
      </footer>
    </>
  );
}
