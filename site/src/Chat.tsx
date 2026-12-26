import { useState } from "react";
import type { Case } from "./types";

const LONG = 420;

/** Chat text uses simple Markdown. Only bold is kept; the other marks are removed. */
function plain(text: string) {
  return text
    .replace(/^#+\s*/gm, "")
    .replace(/^\s*[-*]\s+/gm, "• ")
    .replace(/^\|?[\s|:-]+\|?$/gm, "")
    .replace(/^\|(.+)\|$/gm, (_, row: string) => row.split("|").map((cell) => cell.trim()).join("   "))
    .replace(/\n{3,}/g, "\n\n");
}

function Text({ text }: { text: string }) {
  const parts = plain(text).split(/\*\*(.+?)\*\*/g);
  return <>{parts.map((part, i) => (i % 2 ? <strong key={i}>{part}</strong> : part.replace(/\*/g, "")))}</>;
}

function Message({ who, text }: { who: "customer" | "agent"; text: string }) {
  const [open, setOpen] = useState(false);
  const long = text.length > LONG;
  // A table cannot be read when it is cut in the middle, so the short version ends before it.
  const table = text.search(/^\|/m);
  const cut = table > 0 && table < LONG ? table : text.lastIndexOf(" ", LONG);
  const shown = long && !open ? `${text.slice(0, cut).trimEnd()} ...` : text;
  return (
    <li className={`message ${who}`}>
      <span className="who">{who === "customer" ? "Customer" : "AI agent"}</span>
      <p>
        <Text text={shown} />
      </p>
      {long && (
        <button className="text-button" onClick={() => setOpen(!open)} aria-expanded={open}>
          {open ? "Show less" : "Show the full message"}
        </button>
      )}
    </li>
  );
}

export function Chat({ messages }: { messages: Case["chat"] }) {
  const before = messages.filter((m) => !m.after);
  const after = messages.filter((m) => m.after);
  return (
    <section className="chat" aria-labelledby="chat-title">
      <h3 id="chat-title">Chat with the customer</h3>
      <ol>
        {before.map((m, i) => (
          <Message key={i} {...m} />
        ))}
        <li className="entry">The AI agent enters the payment here</li>
        {after.map((m, i) => (
          <Message key={i} {...m} />
        ))}
      </ol>
      <p className="note">Published test chat with a simulated customer. Messages in between are left out.</p>
    </section>
  );
}
