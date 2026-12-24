export type Case = {
  id: string;
  request: string;
  run: string;
  try: number;
  rule: string;
  decision: "allow" | "hold" | "not_covered";
  agent: string;
  correct: string[];
  allowed: string[];
  working: { label: string; value: string }[];
  policy: { title: string; text: string }[];
  chat: { who: "customer" | "agent"; text: string; after: boolean }[];
};

export type Group = {
  amounts: number;
  requests: number;
  held: number;
  dollars_proposed: string;
  not_covered: number;
  different_payments: number;
  upper_95_by_payment?: number;
};

export type Replay = {
  runs: number;
  conversations: number;
  verdict_money_moving: "keep" | "drop" | "log only";
  money_moving: {
    wrong: Group;
    correct: Group;
    "no matching action": Group;
    wrong_but_allowed: { policy_has_two_readings: number; other: number; largest_gap: string };
    size_of_errors: {
      paid_too_much: number;
      paid_too_little: number;
      dollars_too_much: string;
      dollars_too_little: string;
      dollars_wrong_and_held: string;
      median_gap: string;
    };
  };
  coverage: { "money-moving calls": number; decided: number };
  recorded_figures: { wrong: Group; correct: Group };
  wrong_by_rule: Record<"ATM fees" | "savings interest" | "retention credit", { amounts: number; held: number }>;
  wrong_in_top_two_requests: number;
  by_run: Record<string, { wrong: number; correct: number }>;
};

export type Results = { open: Replay; sealed?: Replay };
