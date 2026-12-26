/** The fine looped pattern printed on cheques and banknotes, drawn from one formula. */
function loops(outer: number, inner: number, pen: number) {
  const points = [];
  const turns = inner; // outer and inner share no factor, so the curve closes after this many turns
  for (let i = 0; i <= 900; i++) {
    const t = (i / 900) * 2 * Math.PI * turns;
    const x = (outer - inner) * Math.cos(t) + pen * Math.cos(((outer - inner) / inner) * t);
    const y = (outer - inner) * Math.sin(t) - pen * Math.sin(((outer - inner) / inner) * t);
    points.push(`${x.toFixed(1)},${y.toFixed(1)}`);
  }
  return points.join(" ");
}

const CURVES = [loops(100, 37, 52), loops(100, 41, 30)];

export function Rosette() {
  return (
    <svg className="rosette" viewBox="-120 -120 240 240" aria-hidden="true">
      {CURVES.map((points) => (
        <polyline key={points.length + points.slice(0, 12)} points={points} fill="none" stroke="currentColor" strokeWidth="0.6" />
      ))}
    </svg>
  );
}
