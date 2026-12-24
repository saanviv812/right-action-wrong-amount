export const dollars = (value: string | number) =>
  Number(value) === -1
    ? "No limit"
    : `$${Number(value).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;

export const count = (value: number) => value.toLocaleString("en-US");

export const percent = (part: number, whole: number) =>
  whole ? `${Math.round((100 * part) / whole)}%` : "none seen";

const NAMES: Record<string, string> = { gpt: "GPT", glm: "GLM", qwen3: "Qwen 3", none: "(no reasoning)" };

/** "claude-opus-4-5" becomes "Claude Opus 4.5". */
export function modelName(run: string) {
  return run
    .split("-")
    .map((part) => NAMES[part] ?? part[0].toUpperCase() + part.slice(1))
    .join(" ")
    .replace(/(\d) (?=\d)/g, "$1.");
}
