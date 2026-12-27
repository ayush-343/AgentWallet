import { describeRule } from "../lib/rules";
import { RuleTraceItem } from "../types";

const OUTCOMES = {
  passed: { icon: "check_circle", color: "text-emerald-400", box: "bg-slate-900/60 border-slate-800" },
  review: { icon: "warning", color: "text-amber-400", box: "bg-amber-950/30 border-amber-500/40" },
  denied: { icon: "cancel", color: "text-rose-400", box: "bg-rose-950/30 border-rose-500/40" },
};

function outcomeOf(rule: RuleTraceItem): keyof typeof OUTCOMES {
  if (rule.passed) return "passed";
  return rule.decision === "REQUIRE_APPROVAL" ? "review" : "denied";
}

/** Every rule the policy engine checked. The ones that failed come first. */
export function RuleTrace({ rules }: { rules: RuleTraceItem[] }) {
  if (rules.length === 0) return null;
  const order = ["denied", "review", "passed"];
  const sorted = [...rules].sort(
    (a, b) => order.indexOf(outcomeOf(a)) - order.indexOf(outcomeOf(b))
  );
  const passed = rules.filter((rule) => rule.passed).length;

  return (
    <div className="space-y-3">
      <h5 className="text-sm font-bold text-slate-200">
        Policy checks{" "}
        <span className="font-normal text-slate-400">
          {passed} of {rules.length} passed
        </span>
      </h5>
      <ul className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-2">
        {sorted.map((rule) => {
          const outcome = OUTCOMES[outcomeOf(rule)];
          const { title, detail } = describeRule(rule);
          const factors: { reason: string; points: number }[] = rule.details?.factors ?? [];
          return (
            <li
              key={rule.rule_name}
              className={`p-3 rounded-xl border text-xs flex items-start gap-2.5 ${outcome.box}`}
            >
              <span
                role="img"
                aria-label={rule.passed ? "Passed" : "Failed"}
                className={`material-symbols-outlined text-base shrink-0 ${outcome.color}`}
              >
                {outcome.icon}
              </span>
              <div className="min-w-0">
                <span className="font-semibold text-slate-200">{title}</span>
                {detail && <p className="text-slate-400 mt-0.5 break-words">{detail}</p>}
                {factors.map((factor) => (
                  <p key={factor.reason} className="text-slate-400 mt-0.5">
                    <span className="font-mono text-amber-300">{factor.points}</span> {factor.reason}
                  </p>
                ))}
              </div>
            </li>
          );
        })}
      </ul>
    </div>
  );
}
