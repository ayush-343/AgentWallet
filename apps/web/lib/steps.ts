import type { AgentStep } from "../types";
import { rupees } from "./rules.ts";

export interface StepDescription {
  title: string;
  detail: string;
  tone: "plain" | "good" | "warning" | "bad";
}

type Data = Record<string, any>;

const DECISIONS: Record<string, [done: string, tested: string, tone: StepDescription["tone"]]> = {
  APPROVE: ["approved", "would be approved", "good"],
  REQUIRE_APPROVAL: ["waits for a person", "would wait for a person", "warning"],
  DENY: ["denied", "would be denied", "bad"],
};

const CHOICES: Record<string, string> = {
  search_catalog: "Chose to search again",
  check_budget: "Chose to look at the budget",
  check_purchase: "Chose to test an item",
  propose_purchase: "Chose to propose a purchase",
};

const inr = (amount: number) => rupees(Math.round(amount * 100));

function order(o: Data): string {
  const parts = [`${o.quantity} × ${o.what}`];
  if (o.price_limit_inr != null) {
    parts.push(`at most ${inr(o.price_limit_inr)}${o.limit_is_per_item ? " each" : ""}`);
  }
  if (o.ask_first) parts.push("ask a person first");
  return parts.join(", ");
}

function found(items: Data[]): string {
  if (items.length === 0) return "Nothing found";
  const names = items.slice(0, 2).map((item) => item.name);
  const rest = items.length - names.length;
  return rest > 0 ? `${names.join(", ")} and ${rest} more` : names.join(" and ");
}

/** What happened in a step, in words. */
export function describeStep({ kind, name, input, output }: AgentStep): StepDescription {
  const plain = (title: string, detail = ""): StepDescription => ({ title, detail, tone: "plain" });

  if (kind === "fallback") {
    return {
      title: "The model could not finish, so keyword matching took over",
      detail: output.reason ?? "",
      tone: "warning",
    };
  }
  if (name === "read_order") return plain("Read the request", order(output));
  if (name === "decide") {
    const call = output.calls?.[0];
    if (!call) return plain("Answered", output.text);
    const { reason, query } = call.arguments;
    return plain(CHOICES[call.tool] ?? `Chose ${call.tool}`, reason ?? (query ? `"${query}"` : ""));
  }
  if (output.error) {
    return { title: "A tool call was refused", detail: output.error, tone: "bad" };
  }
  if (name === "search_catalog") {
    return plain(`Searched for "${input.query}"`, found(output.items ?? []));
  }
  if (name === "check_budget") {
    const { total_left_inr: total, today_left_inr: today } = output;
    return plain("Looked at the budget", `${inr(total)} left in total, ${inr(today)} today`);
  }
  if (name === "propose_purchase" || name === "check_purchase") {
    const isTest = name === "check_purchase";
    const item = `${output.quantity} × ${output.item_name}`;
    const [done, tested, tone] = DECISIONS[output.decision] ?? [output.decision, output.decision, "plain"];
    return {
      title: isTest ? `Tested ${item} without buying it` : `Proposed ${item}`,
      detail: `${inr(output.total_inr)}: ${isTest ? tested : done}`,
      tone,
    };
  }
  return plain(name);
}

export function totals(steps: AgentStep[]) {
  const sum = (value: (step: AgentStep) => number) => steps.reduce((all, step) => all + value(step), 0);
  return {
    modelCalls: steps.filter((step) => step.kind === "model").length,
    tokens: sum((step) => (step.input_tokens ?? 0) + (step.output_tokens ?? 0)),
    seconds: Math.round(sum((step) => step.duration_ms) / 100) / 10,
  };
}
