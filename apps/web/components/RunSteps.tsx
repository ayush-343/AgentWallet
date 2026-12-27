import type { Ref } from "react";
import { runSummary, stepTime } from "../lib/buy";
import { describeStep, type StepDescription } from "../lib/steps";
import type { AgentRun, AgentStep } from "../types";
import { Icon } from "./icons";
import { Panel, Skeleton } from "./ui";

const TONES: Record<StepDescription["tone"], string> = {
  plain: "text-body",
  good: "text-green",
  warning: "text-amber",
  bad: "text-red",
};

function Step({ step }: { step: AgentStep }) {
  const { title, detail, tone } = describeStep(step);
  const isModel = step.kind === "model";
  return (
    <li className="arrive relative flex gap-3.5 pb-4 last:pb-0 before:absolute before:left-4 before:top-9 before:bottom-1 before:w-px before:bg-line last:before:hidden">
      <span className="grid size-8 shrink-0 place-items-center rounded-full bg-hover text-body">
        <Icon name={isModel ? "model" : "code"} className="size-[18px]" />
      </span>
      <div className="min-w-0 flex-1 break-words">
        <p className="flex justify-between gap-4 text-sm text-mute">
          {isModel ? "Model" : "Code"}
          <span className="shrink-0">{stepTime(step.duration_ms)}</span>
        </p>
        <h3 className="font-semibold text-pretty">{title}</h3>
        {detail && <p className={TONES[tone]}>{detail}</p>}
      </div>
    </li>
  );
}

interface RunStepsProps {
  run: AgentRun;
  isWorking: boolean;
  /** Said under the heading, when this run replaced another purchase. */
  note?: string | null;
  headingRef?: Ref<HTMLHeadingElement>;
}

/** Every step of a run, as it happens. */
export function RunSteps({ run, isWorking, note, headingRef }: RunStepsProps) {
  const hasProposal = run.proposal_id !== null;
  const usesModel = run.provider === "ollama" || run.provider === "claude";

  return (
    <Panel aria-labelledby="run-steps" className="p-5">
      <h2 ref={headingRef} id="run-steps" tabIndex={-1} className="text-lg font-semibold tracking-heading">
        What the agent did
      </h2>
      <p className="mt-0.5 text-body text-pretty break-words">
        {note ?? (usesModel ? "The model reads the request and suggests an item. Code runs every search and makes every decision." : runSummary(run))}
      </p>

      <ol aria-live="polite" className="mt-4">
        {run.steps.map((step) => <Step key={step.position} step={step} />)}
        {isWorking && (
          <li className="flex items-center gap-3.5 text-mute">
            <Skeleton className="size-8 shrink-0 !rounded-full" />
            Working on the next step
          </li>
        )}
      </ol>

      {/* A suggestion, or an answer without a proposal, is shown beside the steps */}
      {!isWorking && hasProposal && run.answer && !run.suggestion && (
        <p className="mt-5 border-t border-line pt-4 text-body max-w-[75ch]">{run.answer}</p>
      )}
      {!isWorking && !hasProposal && run.state === "COMPLETED" && (
        <p className="mt-5 border-t border-line pt-4 text-body">Nothing was proposed, so no money was set aside.</p>
      )}

      {(usesModel || note) && !isWorking && <p className="mt-4 text-sm text-mute break-words">{runSummary(run)}</p>}
    </Panel>
  );
}
