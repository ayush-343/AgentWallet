"use client";

import { useEffect, useRef, useState, type FormEvent, type ReactNode } from "react";
import { api } from "../lib/api";
import { categoryName } from "../lib/keys";
import { categoryChoices, parseRupees, readDraft, STARTING_DRAFT, type PolicyDraft } from "../lib/policyPreview";
import { rupees } from "../lib/rules";
import type { AgentApiKey, Policy, UserProfile } from "../types";
import { CodeBlock } from "./CodeBlock";
import { Icon } from "./icons";
import { EnvelopeTable } from "./policy/EnvelopeTable";
import { LimitFields } from "./policy/LimitFields";
import { useDraftErrors } from "./policy/useDraftErrors";
import { Button, Field, Input, Notice, Panel } from "./ui";

interface SetupScreenProps {
  onComplete: (user: UserProfile, policy: Policy) => void;
  onCancel: () => void;
  currentName: string;
  paymentsSimulated: boolean;
}

const STEPS = [
  ["Your name", "It appears in the dashboard."],
  ["Limits", "Every purchase by an agent is checked against these."],
  ["Envelopes", "An envelope is the budget for one category. Agents can buy only in the categories that have one."],
  ["First agent", "The agent gets its own key. With it, the agent can ask for purchases, but not approve them."],
] as const;

/** What was created. The key can still be missing when its request failed. */
interface Created {
  user: UserProfile;
  policy: Policy;
  key: AgentApiKey | null;
}

export function SetupScreen({ onComplete, onCancel, currentName, paymentsSimulated }: SetupScreenProps) {
  const [step, setStep] = useState(0);
  const [ownerName, setOwnerName] = useState(currentName);
  const [draft, setDraft] = useState(STARTING_DRAFT);
  const [agentName, setAgentName] = useState("Cloud scaling bot");
  const [agentCategories, setAgentCategories] = useState(["cloud_compute", "saas_subscriptions"]);
  const [created, setCreated] = useState<Created | null>(null);
  const [isCreating, setIsCreating] = useState(false);
  const [failure, setFailure] = useState<string | null>(null);
  const formRef = useRef<HTMLFormElement>(null);
  const titleRef = useRef<HTMLHeadingElement>(null);
  const hasMoved = useRef(false);

  const categories = draft.envelopes.map((envelope) => envelope.category);
  const { policy, errors: draftErrors } = readDraft({ ...draft, allowed: categories });
  const errors = { ...draftErrors };
  if (ownerName.trim().length < 2) errors.ownerName = "Enter a name with at least 2 letters.";
  if (agentName.trim().length < 2) errors.agentName = "Enter a name with at least 2 letters.";

  /** Only the mistakes on this step. Earlier steps are already correct. */
  const isOnStep = (field: string) => {
    if (field === "ownerName") return step === 0;
    if (field === "agentName") return step === 3;
    return field.startsWith("envelopes.") ? step === 2 : step === 1;
  };
  const stepErrors = Object.fromEntries(Object.entries(errors).filter(([field]) => isOnStep(field)));
  const { shown, reveal, revealIn } = useDraftErrors(stepErrors);
  const isDone = created?.key != null;

  // Start reading at the top of a new step, but leave the focus alone when the page opens.
  useEffect(() => {
    if (!hasMoved.current) return;
    window.scrollTo(0, 0);
    titleRef.current?.focus({ preventScroll: true });
  }, [step, isDone]);

  const goTo = (next: number) => {
    hasMoved.current = true;
    setFailure(null);
    setStep(next);
  };
  const change = (changes: Partial<PolicyDraft>) => setDraft((current) => ({ ...current, ...changes }));

  // A category stays ticked when its envelope is removed on an earlier step.
  const ticked = agentCategories.filter((code) => categories.includes(code));
  const keyCategories = ticked.length > 0 ? ticked : categories;

  const create = async () => {
    if (!policy) return;
    setIsCreating(true);
    setFailure(null);
    // After a failed key, only the key is tried again. Otherwise each try would add a policy version.
    let done = created;
    try {
      if (!done) {
        const user = await api.updateMyProfile(ownerName.trim());
        done = { user, policy: await api.createPolicy(policy), key: null };
        setCreated(done);
      }
      const key = await api.createAgentKey({
        name: agentName.trim(),
        allowed_categories: keyCategories,
        max_tx_amount_paise: policy.per_transaction_limit_paise,
      });
      hasMoved.current = true;
      setCreated({ ...done, key });
    } catch (err) {
      const reason = err instanceof Error && err.message ? err.message : "Something went wrong.";
      setFailure(done ? `The policy is active, but the agent's key was not created. ${reason}` : `Nothing was activated. ${reason}`);
    } finally {
      setIsCreating(false);
    }
  };

  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (Object.keys(stepErrors).length > 0) return revealIn(formRef.current!);
    if (step < STEPS.length - 1) return goTo(step + 1);
    create();
  };

  if (created?.key && policy) {
    return (
      <Page title="Set up your wallet">
        <Panel aria-labelledby="setup-done" className="mt-6 px-5 sm:px-8 py-7">
          <h2 id="setup-done" ref={titleRef} tabIndex={-1} className="text-xl font-semibold tracking-heading outline-none">
            Your policy is active
          </h2>
          <p className="mt-1 text-body max-w-[65ch]">
            Agents can now spend up to {rupees(created.policy.total_limit_paise)}, minus anything already spent or held.
          </p>
          <div className="mt-6 space-y-3">
            <Notice tone="waiting">Copy the agent&apos;s key now. It is not shown again.</Notice>
            <CodeBlock label={`Key for ${created.key.name}`} code={created.key.raw_key ?? ""} wrap />
          </div>
          <dl className="mt-6 border-b border-line">
            <Fact name="Total limit">{rupees(created.policy.total_limit_paise)}</Fact>
            <Fact name="Envelopes">{policy.envelopes.length}</Fact>
            <Fact name="Payments">{paymentsSimulated ? "Simulated" : "Razorpay test mode"}</Fact>
          </dl>
          <Button look="primary" size="lg" className="mt-7 w-full" onClick={() => onComplete(created.user, created.policy)}>
            Open the dashboard
          </Button>
        </Panel>
      </Page>
    );
  }

  const [title, help] = STEPS[step];
  return (
    <Page
      title="Set up your wallet"
      action={!created && <Button look="quiet" onClick={onCancel} disabled={isCreating}>Cancel</Button>}
    >
      <Progress step={step} />
      <Panel aria-labelledby="setup-step" className="mt-6">
        <form ref={formRef} onSubmit={submit} onBlur={reveal} noValidate>
          <fieldset disabled={isCreating} className="min-w-0 px-5 sm:px-8 pt-7 pb-8">
            <h2 id="setup-step" ref={titleRef} tabIndex={-1} className="text-xl font-semibold tracking-heading outline-none">{title}</h2>
            <p className="mt-1 mb-6 text-mute max-w-[65ch]">{help}</p>

            {step === 0 && (
              <div className="space-y-6">
                <Field id="owner-name" label="Name" error={shown.ownerName}>
                  <Input
                    id="owner-name"
                    value={ownerName}
                    maxLength={100}
                    autoComplete="name"
                    aria-invalid={Boolean(shown.ownerName)}
                    aria-describedby={shown.ownerName ? "owner-name-help" : undefined}
                    onChange={(event) => setOwnerName(event.target.value)}
                    className="sm:max-w-sm"
                  />
                </Field>
                <Notice>
                  At the end, the new policy replaces the active one. Money already spent or held still counts against
                  the new limits.
                </Notice>
                <p className="text-body max-w-[65ch]">
                  {paymentsSimulated
                    ? "The server has no Razorpay keys, so payments will be simulated. To use Razorpay's test mode, set RAZORPAY_KEY_ID and RAZORPAY_KEY_SECRET on the server."
                    : "Payments will go through Razorpay's test mode, using the keys set on the server."}
                </p>
              </div>
            )}

            {step === 1 && (
              <div className="space-y-6">
                <Field id="policy-name" label="Policy name" error={shown.name}>
                  <Input
                    id="policy-name"
                    value={draft.name}
                    maxLength={255}
                    autoComplete="off"
                    aria-invalid={Boolean(shown.name)}
                    aria-describedby={shown.name ? "policy-name-help" : undefined}
                    onChange={(event) => change({ name: event.target.value })}
                  />
                </Field>
                <LimitFields draft={draft} errors={shown} onChange={change} />
              </div>
            )}

            {step === 2 && (
              <>
                <p aria-live="polite" className="mb-5 font-medium">{divided(draft)}</p>
                <EnvelopeTable
                  envelopes={draft.envelopes}
                  errors={shown}
                  choices={categoryChoices().filter((code) => !draft.blocked.includes(code))}
                  keepOne
                  onChange={(envelopes) => change({ envelopes })}
                />
              </>
            )}

            {step === 3 && (
              <div className="space-y-6">
                <Field id="agent-name" label="Agent name" error={shown.agentName}>
                  <Input
                    id="agent-name"
                    value={agentName}
                    maxLength={255}
                    autoComplete="off"
                    aria-invalid={Boolean(shown.agentName)}
                    aria-describedby={shown.agentName ? "agent-name-help" : undefined}
                    onChange={(event) => setAgentName(event.target.value)}
                  />
                </Field>
                <fieldset aria-describedby="agent-categories-help" className="min-w-0">
                  <legend className="mb-1.5 font-medium">What it may buy</legend>
                  <div className="grid sm:grid-cols-2 gap-x-6">
                    {draft.envelopes.map(({ category, name }) => (
                      <label key={category} className="flex items-start gap-3 py-2.5 cursor-pointer text-body">
                        <input
                          type="checkbox"
                          checked={ticked.includes(category)}
                          onChange={() =>
                            setAgentCategories(ticked.includes(category) ? ticked.filter((code) => code !== category) : [...ticked, category])
                          }
                          className="mt-0.5 size-[18px] shrink-0 accent-blue"
                        />
                        <span className="min-w-0 break-words">{name}</span>
                      </label>
                    ))}
                  </div>
                  <p id="agent-categories-help" className="mt-1.5 text-sm text-mute">With none ticked, the key works for all of them.</p>
                </fieldset>
                {policy && !created && (
                  <section aria-labelledby="setup-summary">
                    <h3 id="setup-summary" className="text-lg font-semibold tracking-heading">What will be created</h3>
                    <dl className="mt-3 border-b border-line">
                      <Fact name="Policy">{policy.name}</Fact>
                      <Fact name="Limits">
                        {rupees(policy.total_limit_paise)} in total, {rupees(policy.daily_limit_paise)} per day,{" "}
                        {rupees(policy.per_transaction_limit_paise)} per purchase
                      </Fact>
                      <Fact name="Automatic up to">{rupees(policy.approval_threshold_paise)}</Fact>
                      <Fact name="Envelopes">
                        {policy.envelopes.map((envelope) => (
                          <span key={envelope.category_code} className="block">{envelope.name}: {rupees(envelope.allocated_paise)}</span>
                        ))}
                      </Fact>
                      <Fact name="Agent key">
                        {agentName.trim() || "No name yet"}, up to {rupees(policy.per_transaction_limit_paise)} per purchase in{" "}
                        {draft.envelopes.filter(({ category }) => keyCategories.includes(category)).map(({ name }) => name).join(", ")}
                      </Fact>
                      <Fact name="Also set">
                        {policy.allowed_merchant_ids.length} approved sellers, trust score of at least{" "}
                        {policy.min_trust_score_auto_approve} for automatic approval, and these categories blocked:{" "}
                        {policy.blocked_categories.map(categoryName).join(", ")}. You can change them on the Policy screen.
                      </Fact>
                    </dl>
                  </section>
                )}
              </div>
            )}
          </fieldset>

          <footer className="border-t border-line px-5 sm:px-8 py-5">
            {failure && <Notice tone="bad" className="mb-4">{failure}</Notice>}
            <div className="flex flex-wrap justify-between gap-3">
              {created ? (
                <Button onClick={() => onComplete(created.user, created.policy)} disabled={isCreating}>Continue without a key</Button>
              ) : (
                <Button onClick={() => goTo(step - 1)} disabled={step === 0 || isCreating}>Back</Button>
              )}
              <Button look="primary" type="submit" busy={isCreating && "Creating"}>
                {created ? "Try the key again" : step < STEPS.length - 1 ? "Next" : "Create the policy and the key"}
              </Button>
            </div>
          </footer>
        </form>
      </Panel>
    </Page>
  );
}

/** How much of the total limit the envelopes take. */
function divided({ total, envelopes }: PolicyDraft): string {
  const limit = parseRupees(total) ?? 0;
  const sum = envelopes.reduce((paise, envelope) => paise + (parseRupees(envelope.budget) ?? 0), 0);
  if (sum > limit) {
    return `The envelopes add up to ${rupees(sum)}, more than the total limit of ${rupees(limit)}. The total limit still applies.`;
  }
  const rest = sum === limit ? "" : ` ${rupees(limit - sum)} is not in an envelope.`;
  return `${rupees(sum)} of ${rupees(limit)} is divided into envelopes.${rest}`;
}

function Page({ title, action, children }: { title: string; action?: ReactNode; children: ReactNode }) {
  return (
    <div className="min-h-dvh">
      <header className="h-16 bg-white border-b border-line px-4 sm:px-6 flex items-center justify-between">
        <p className="flex items-center gap-2.5 text-lg font-bold tracking-heading">
          <Icon name="wallet" className="size-6 text-blue" />
          AgentWallet
        </p>
        {action}
      </header>
      <main className="mx-auto w-full max-w-[720px] px-4 py-8 sm:py-12">
        <h1 className="text-2xl font-bold tracking-display">{title}</h1>
        {children}
      </main>
    </div>
  );
}

function Progress({ step }: { step: number }) {
  return (
    <div className="mt-4">
      <p className="text-mute">
        Step {step + 1} of {STEPS.length}<span className="sm:hidden">: {STEPS[step][0]}</span>
      </p>
      <ol className="mt-3 grid grid-cols-4 gap-2">
        {STEPS.map(([name], index) => (
          <li key={name} aria-current={index === step ? "step" : undefined} className="min-w-0">
            <span className={`block h-1 rounded-full ${index <= step ? "bg-blue" : "bg-line"}`} />
            <span className={`hidden sm:flex items-center gap-1.5 mt-2 text-sm ${index === step ? "font-semibold text-ink" : "text-mute"}`}>
              {name}
              {index < step && <Icon name="check" className="size-4 text-mute" label="done" />}
            </span>
          </li>
        ))}
      </ol>
    </div>
  );
}

function Fact({ name, children }: { name: string; children: ReactNode }) {
  return (
    <div className="border-t border-line py-3 sm:grid sm:grid-cols-[160px_minmax(0,1fr)] gap-4">
      <dt className="font-medium text-ink">{name}</dt>
      <dd className="text-body break-words">{children}</dd>
    </div>
  );
}
