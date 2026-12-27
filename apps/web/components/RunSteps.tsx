import { rupees } from "../lib/rules";
import { describeStep, StepDescription, totals } from "../lib/steps";
import type { AgentRun, Suggestion } from "../types";

const TONES: Record<StepDescription["tone"], string> = {
  plain: "text-slate-400",
  good: "text-emerald-300",
  warning: "text-amber-300",
  bad: "text-rose-300",
};

function readBy(run: AgentRun): string {
  if (run.provider === "caller") return "The item was chosen directly, so no model was used";
  if (run.provider === "deterministic") return "Read by keyword matching";
  return `Read by ${run.model}`;
}

function seconds(ms: number): string {
  return ms < 100 ? "under 0.1 s" : `${(ms / 1000).toFixed(1)} s`;
}

interface RunStepsProps {
  run: AgentRun;
  isWorking: boolean;
  onTakeSuggestion: (suggestion: Suggestion) => void;
}

/** Every step of a run, as it happens. */
export function RunSteps({ run, isWorking, onTakeSuggestion }: RunStepsProps) {
  const { modelCalls, tokens, seconds: total } = totals(run.steps);
  const { suggestion } = run;

  return (
    <section
      aria-labelledby="run-steps"
      className="p-6 rounded-2xl bg-[#0C2340]/60 border border-slate-800/90 space-y-4"
    >
      <div className="flex flex-col md:flex-row md:items-baseline justify-between gap-x-6 gap-y-1">
        <h4 id="run-steps" className="text-sm font-bold text-slate-100">
          What the agent did
        </h4>
        <p className="text-xs text-slate-400 tabular-nums">
          {readBy(run)}
          {modelCalls > 0 &&
            `. ${modelCalls} model ${modelCalls === 1 ? "call" : "calls"}, ${tokens.toLocaleString("en-IN")} tokens, ${total.toFixed(1)} s`}
        </p>
      </div>
      <p className="text-sm text-slate-300 break-words">&ldquo;{run.request}&rdquo;</p>

      <ol aria-live="polite" className="divide-y divide-slate-800/80 border-y border-slate-800/80">
        {run.steps.map((step) => {
          const { title, detail, tone } = describeStep(step);
          const isModel = step.kind === "model";
          return (
            <li key={step.position} className="py-2.5 flex flex-wrap sm:flex-nowrap items-start gap-x-3 gap-y-1.5 text-xs">
              <span
                className={`w-14 shrink-0 py-0.5 rounded-md text-center font-semibold border ${
                  isModel
                    ? "text-cyan-300 border-cyan-500/40 bg-cyan-500/10"
                    : "text-slate-300 border-slate-700 bg-slate-900/70"
                }`}
              >
                {isModel ? "Model" : "Code"}
              </span>
              <div className="order-last sm:order-none basis-full sm:basis-0 grow min-w-0 pt-0.5">
                <span className="font-semibold text-slate-200 break-words">{title}</span>
                {detail && <p className={`mt-0.5 break-words ${TONES[tone]}`}>{detail}</p>}
              </div>
              <span className="shrink-0 ml-auto pt-0.5 text-right text-slate-400 tabular-nums">
                {seconds(step.duration_ms)}
              </span>
            </li>
          );
        })}
        {isWorking && (
          <li className="py-2.5 flex items-center gap-3 text-xs text-slate-300">
            <span className="w-14 shrink-0 text-center">
              <span
                aria-hidden="true"
                className="material-symbols-outlined text-base text-cyan-400 animate-spin motion-reduce:animate-none"
              >
                progress_activity
              </span>
            </span>
            Working on the next step
          </li>
        )}
      </ol>

      {!isWorking && run.answer && !suggestion && (
        <p className="text-sm text-slate-200 leading-relaxed max-w-[75ch]">{run.answer}</p>
      )}
      {!isWorking && !run.proposal_id && run.state !== "FAILED" && (
        <p className="text-xs text-slate-400">Nothing was proposed, so no money was set aside.</p>
      )}

      {!isWorking && suggestion && (
        <div className="p-4 rounded-xl bg-slate-900/70 border border-slate-700 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="text-sm">
            <p className="font-semibold text-slate-100">
              {suggestion.quantity > 1 && `${suggestion.quantity} × `}
              {suggestion.item_name}, {rupees(suggestion.amount_paise)}
            </p>
            <p className="text-xs text-slate-400 mt-0.5">
              {suggestion.decision === "APPROVE"
                ? "The policy would approve this one."
                : "The policy allows this one, after you approve it."}
            </p>
          </div>
          <button
            type="button"
            onClick={() => onTakeSuggestion(suggestion)}
            className="shrink-0 px-4 py-2 rounded-xl text-xs font-bold text-black bg-cyan-400 hover:bg-cyan-300 transition-colors"
          >
            Propose this instead
          </button>
        </div>
      )}

      {modelCalls > 0 && (
        <p className="text-xs text-slate-400">
          The model reads the request and suggests an item. Code runs every search and makes every
          decision.
        </p>
      )}
    </section>
  );
}
