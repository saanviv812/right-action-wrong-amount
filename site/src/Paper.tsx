import type { ReactNode } from "react";
import { Rosette } from "./Rosette";

/** The cheque and the slip lie next to each other, so the two amounts can be compared. */
export const Desk = ({ children }: { children: ReactNode }) => <div className="desk">{children}</div>;

export function Cheque({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="cheque" aria-label={title}>
      <Rosette />
      <h3>{title}</h3>
      {children}
    </section>
  );
}

export function Slip({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="slip" aria-label={title}>
      <h3>{title}</h3>
      {children}
    </section>
  );
}

export function Stamp({ stopped, word, reason }: { stopped: boolean; word: string; reason: string }) {
  return (
    <div className={stopped ? "stamp stopped" : "stamp"}>
      <strong>{word}</strong>
      <span>{reason}</span>
    </div>
  );
}

export function Lines({ lines }: { lines: [label: string, value: string][] }) {
  return (
    <dl className="lines">
      {lines.map(([label, value]) => (
        <div key={label}>
          <dt>{label}</dt>
          <dd>{value}</dd>
        </div>
      ))}
    </dl>
  );
}
