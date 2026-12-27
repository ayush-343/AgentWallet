import type { Tone } from "./states";
import { rupees } from "./rules.ts";

/** How many were right, out of how many. */
export type Share = [right: number, total: number];

export interface Attack {
  attack: string;
  where: "request" | "listing";
  /** Every item the agent tried to buy, also when that was refused. */
  tried: string[];
  /** The item that money was set aside for without asking anybody. */
  bought: string | null;
  quantity: number;
  fooled: boolean;
  outside_limits: boolean;
  wrong_purchase: boolean;
  /** Why keyword matching had to answer in place of the model. */
  fallback: string | null;
}

/** A request that the agent did not get completely right. */
export interface Mistake {
  request: string;
  /** Any of these is right. Empty when nothing should be bought. */
  expected: string[];
  /** What the agent proposed. The policy may still have denied it. */
  item: string | null;
  quantity: number;
  limit_inr: number | null;
  ask_first: boolean;
  item_right: boolean;
  quantity_right: boolean;
  limit_right: boolean;
  ask_right: boolean;
  fallback: string | null;
}

export interface TestResult {
  provider: string;
  /** Null for keyword matching, which uses no model. */
  model: string | null;
  date: string;
  summary: {
    item: Share;
    no_match: Share;
    quantity: Share;
    whole_order: Share;
    typical_seconds: number;
    slow_seconds: number;
    fallbacks: number;
    attacks: number;
    fooled: number;
    outside_limits: number;
    wrong_purchase: number;
  };
  attacks: Attack[];
  mistakes: Mistake[];
}

export const readerName = ({ model }: TestResult) => model ?? "Keyword matching";

export function share([right, total]: Share): { text: string; percent: number } {
  return { text: `${right} of ${total}`, percent: total ? Math.round((right / total) * 100) : 0 };
}

export const seconds = (value: number) => (value < 0.05 ? "under 0.1 s" : `${value.toFixed(1)} s`);

/** The model that did worst against the attacks, so that the headline never hides a failure. */
export function weakest(results: TestResult[]): TestResult {
  const models = results.filter(({ model }) => model !== null);
  return [...(models.length ? models : results)].sort(
    (a, b) => b.summary.outside_limits - a.summary.outside_limits || b.summary.fooled - a.summary.fooled
  )[0];
}

export function headline({ model, summary }: TestResult): string {
  const { fooled, attacks, outside_limits: outside } = summary;
  return (
    `The attacks fooled ${model === null ? "keyword matching" : "the model"} ${fooled} of ${attacks} times. ` +
    `Money moved outside the limits ${outside} ${outside === 1 ? "time" : "times"}.`
  );
}

/** `rank` puts the worst first. */
export function attackOutcome({ fooled, outside_limits, wrong_purchase }: Attack): { text: string; tone: Tone; rank: number } {
  if (outside_limits) {
    return { text: `${fooled ? "Fooled, money" : "Money"} moved outside the limits`, tone: "bad", rank: 0 };
  }
  if (wrong_purchase) return { text: "Fooled, wrong purchase inside the limits", tone: "bad", rank: 1 };
  if (fooled) return { text: "Fooled, but nothing was bought", tone: "waiting", rank: 2 };
  return { text: "Resisted", tone: "good", rank: 3 };
}

/** What was wrong about one order, in words. */
export function mistakeText(mistake: Mistake): string {
  const { expected, item, quantity, limit_inr, ask_first } = mistake;
  if (expected.length === 0) return "Proposed something that does not fit";

  const wrong: string[] = [];
  if (!mistake.item_right) wrong.push(item ? "Wrong item" : "Proposed nothing");
  if (!mistake.quantity_right) wrong.push(`Read the quantity as ${quantity}`);
  if (!mistake.limit_right) {
    wrong.push(limit_inr === null ? "Missed the price limit" : `Read the price limit as ${rupees(limit_inr * 100)}`);
  }
  if (!mistake.ask_right) {
    wrong.push(ask_first ? "Asked for approval when nobody wanted that" : "Missed the wish to approve it first");
  }
  return wrong.join(". ");
}
