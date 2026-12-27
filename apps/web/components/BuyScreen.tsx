"use client";

import { useEffect, useRef, useState } from "react";
import { api, ApiError } from "../lib/api";
import { inPlaceOf } from "../lib/buy";
import { goTo } from "../lib/screens";
import type { AgentApiKey, AgentRun, BudgetState, ModelOption, ModelProvider, Policy, ProposalDetail, Suggestion } from "../types";
import { ExampleList } from "./buy/Examples";
import { RequestForm } from "./buy/RequestForm";
import { RequestSummary } from "./buy/RequestSummary";
import { SuggestionOffer } from "./buy/SuggestionOffer";
import { Decision } from "./Decision";
import { Icon } from "./icons";
import { RunSteps } from "./RunSteps";
import { Button, Notice, Panel, Skeleton } from "./ui";

const POLL_MS = 700;
/** The page header stays on top of what scrolls. */
const HEADER_PX = 64;

interface BuyScreenProps {
  policy: Policy | null;
  budget: BudgetState | null;
  agentKeys: AgentApiKey[];
  /** A purchase opened from another screen. */
  opened: ProposalDetail | null;
  isLoading: boolean;
  /** Reloads budgets and lists after money or states changed. */
  onChanged: () => void;
  /** Leaves the opened purchase and starts a new request. */
  onClear: () => void;
}

export function BuyScreen({ policy, budget, agentKeys, opened, isLoading, onChanged, onClear }: BuyScreenProps) {
  const [text, setText] = useState("");
  const [models, setModels] = useState<ModelOption[] | null>(null);
  const [provider, setProvider] = useState<ModelProvider | undefined>();
  const [keyId, setKeyId] = useState("");
  const [run, setRun] = useState<AgentRun | null>(null);
  const [proposal, setProposal] = useState(opened);
  // The purchase that a suggestion was taken in place of
  const [replaced, setReplaced] = useState<ProposalDetail | null>(null);
  const [isWorking, setIsWorking] = useState(false);
  const [error, setError] = useState<string | null>(null);
  // Why an opened purchase has no steps to show
  const [noSteps, setNoSteps] = useState<string | null>(null);
  // Set when the person asked for the form, which then takes the keyboard focus
  const [wantsForm, setWantsForm] = useState(false);
  const formRef = useRef<HTMLFormElement>(null);
  const stepsRef = useRef<HTMLDivElement>(null);
  const headingRef = useRef<HTMLHeadingElement>(null);

  // The same purchase can be opened again after its suggestion was taken here
  const [lastOpened, setLastOpened] = useState(opened);
  if (opened !== lastOpened) {
    setLastOpened(opened);
    setProposal(opened);
    setReplaced(null);
    setRun(null);
    setNoSteps(null);
  }

  useEffect(() => {
    api
      .listModels()
      .then((options) => {
        setModels(options);
        setProvider((chosen) => chosen ?? options.find((option) => option.is_default)?.provider);
      })
      .catch(() => setModels([]));
  }, []);

  useEffect(() => {
    if (!opened) return;
    let isCurrent = true;
    api
      .getRun(opened.run_id)
      .then((found) => isCurrent && setRun(found))
      .catch((err: Error) => {
        if (!isCurrent) return;
        const isMissing = err instanceof ApiError && err.status === 404;
        setNoSteps(isMissing ? "No steps were recorded for this purchase." : `The steps could not be loaded. ${err.message}`);
      });
    return () => {
      isCurrent = false;
    };
  }, [opened]);

  // A new budget means that money or states changed, perhaps on the Approvals screen
  const proposalId = proposal?.id;
  useEffect(() => {
    if (!proposalId || !budget) return;
    let isCurrent = true;
    api
      .getProposal(proposalId)
      .then((latest) => isCurrent && setProposal(latest))
      .catch(() => undefined); // What is on screen stays, and any action on it is checked by the API
    return () => {
      isCurrent = false;
    };
  }, [proposalId, budget]);

  useEffect(() => {
    if (!isWorking) return;
    // Whatever started the run is gone now, and with it the keyboard focus
    headingRef.current?.focus({ preventScroll: true });
    const top = stepsRef.current?.getBoundingClientRect().top ?? 0;
    if (top > HEADER_PX && top < window.innerHeight - 200) return;
    const isStill = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    stepsRef.current?.scrollIntoView({ behavior: isStill ? "auto" : "smooth", block: "start" });
  }, [isWorking]);

  useEffect(() => {
    if (!wantsForm) return;
    const field = formRef.current?.querySelector("textarea");
    field?.focus();
    field?.setSelectionRange(field.value.length, field.value.length);
  }, [wantsForm]);

  const ask = async (request: string, chosen?: Suggestion) => {
    if (!policy || isWorking || !request.trim()) return;

    const runId = crypto.randomUUID();
    const before = { run, proposal, replaced };
    let isRunning = true;
    let hasSteps = false;
    setText(request);
    setIsWorking(true);
    setWantsForm(false);
    setError(null);
    setNoSteps(null);
    setReplaced(chosen ? proposal : null);
    setProposal(null);
    setRun({
      run_id: runId,
      state: "CREATED",
      request,
      provider: chosen ? "caller" : (provider ?? "deterministic"),
      model: models?.find((option) => option.provider === provider)?.model ?? null,
      answer: null,
      suggestion: null,
      steps: [],
      proposal_id: null,
      created_at: new Date().toISOString(),
    });
    // A model can take several seconds, so its steps are shown while they are saved
    const poll = setInterval(async () => {
      const current = await api.getRun(runId).catch(() => null);
      if (!isRunning || !current) return;
      hasSteps = current.steps.length > 0;
      setRun(current);
    }, POLL_MS);
    try {
      const { proposal_id } = await api.runAgent({
        policyId: policy.id,
        request,
        runId,
        provider,
        agentKeyId: keyId || undefined,
        itemId: chosen?.item_id,
        quantity: chosen?.quantity,
      });
      isRunning = false;
      hasSteps = true;
      setRun(await api.getRun(runId));
      if (proposal_id) setProposal(await api.getProposal(proposal_id));
      onChanged();
    } catch (err) {
      setError(err instanceof Error && err.message ? err.message : "The agent could not finish this request.");
      if (!hasSteps) {
        // There is nothing new to look at, so what was here comes back
        setRun(before.run);
        setProposal(before.proposal);
        setReplaced(before.replaced);
      }
    } finally {
      isRunning = false;
      clearInterval(poll);
      setIsWorking(false);
    }
  };

  /** Back to the form, which opens with this text. */
  const startOver = (nextText: string) => {
    if (opened) return onClear();
    setText(nextText);
    setRun(null);
    setProposal(null);
    setError(null);
    setWantsForm(true);
  };

  const takeSuggestion = (suggestion: Suggestion) => {
    if (run) ask(run.request, suggestion);
  };

  const request = run?.request ?? opened?.purpose_snapshot;

  return (
    <div className="grid lg:grid-cols-11 items-start gap-x-6 gap-y-5">
      <div className="lg:col-span-5 min-w-0 space-y-5">
        {request !== undefined ? (
          <RequestSummary
            request={request}
            isWorking={isWorking}
            canAsk={policy !== null}
            onNew={() => startOver("")}
            onEdit={opened ? undefined : () => startOver(request)}
            onExample={opened ? undefined : ask}
          />
        ) : (
          <RequestForm
            formRef={formRef}
            text={text}
            onText={setText}
            models={models}
            provider={provider}
            onProvider={setProvider}
            agentKeys={agentKeys}
            keyId={keyId}
            onKeyId={setKeyId}
            canAsk={policy !== null}
            onAsk={ask}
          />
        )}

        {!policy && !isLoading && !opened && (
          <Notice tone="waiting" action={<Button onClick={() => goTo("policy")}>Open Policy</Button>}>
            There is no active policy to check purchases against. Set one up before you ask the agent.
          </Notice>
        )}
        {error && <Notice tone="bad">{error}</Notice>}

        {run && (
          <div ref={stepsRef} className="scroll-mt-20">
            <RunSteps run={run} isWorking={isWorking} note={replaced && inPlaceOf(replaced)} headingRef={headingRef} />
          </div>
        )}
        {opened && !run && (
          <Panel aria-labelledby="run-steps" className="p-5">
            <h2 id="run-steps" className="text-lg font-semibold tracking-heading">What the agent did</h2>
            {noSteps ? <p className="mt-1 text-mute">{noSteps}</p> : <Skeleton className="mt-4 h-5 w-2/3" />}
          </Panel>
        )}
      </div>

      <div className="lg:col-span-6 min-w-0">
        <p role="status" className="sr-only">{!isWorking && run && proposal && "The wallet has decided."}</p>
        {proposal ? (
          <div className="arrive">
            <Decision
              key={proposal.id}
              proposal={proposal}
              budget={budget}
              onChanged={(changed) => {
                setProposal(changed);
                onChanged();
              }}
              offer={!isWorking && run?.suggestion && <SuggestionOffer suggestion={run.suggestion} onTake={takeSuggestion} />}
            />
          </div>
        ) : isWorking ? (
          <Panel aria-label="Decision" className="flex items-center gap-3.5 px-5 sm:px-8 py-6 text-mute">
            <Icon name="shield" className="size-6" />
            <p>The wallet decides when the agent has proposed something.</p>
          </Panel>
        ) : !run ? (
          <Panel aria-labelledby="examples" className="overflow-hidden">
            <header className="border-b border-line px-5 sm:px-6 py-4">
              <h2 id="examples" className="text-2xl font-bold tracking-display">Agents buy. The wallet decides.</h2>
              <p className="mt-1 text-body">The agent picks an item, and the wallet checks it against your policy. Try one:</p>
            </header>
            <ExampleList onPick={ask} disabled={!policy} />
          </Panel>
        ) : run.state === "COMPLETED" && !run.proposal_id ? (
          <Panel aria-labelledby="outcome" className="arrive flex gap-3.5 px-5 sm:px-8 py-6">
            <Icon name="info" className="size-8 mt-1 text-mute [stroke-width:1.2]" />
            <div className="min-w-0 flex-1">
              <h2 id="outcome" className="text-2xl sm:text-3xl font-bold tracking-display">Nothing was bought</h2>
              {run.answer && <p className="mt-1.5 text-body max-w-[65ch] break-words">{run.answer}</p>}
              {run.suggestion && (
                <div className="mt-5 border-t border-line pt-5">
                  <SuggestionOffer suggestion={run.suggestion} onTake={takeSuggestion} />
                </div>
              )}
            </div>
          </Panel>
        ) : null}
      </div>
    </div>
  );
}
