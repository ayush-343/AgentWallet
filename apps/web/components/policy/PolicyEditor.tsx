"use client";

import { useRef, useState, type FormEvent, type ReactNode } from "react";
import { api } from "../../lib/api";
import {
  categoryChoices,
  dateField,
  draftOf,
  endOfDay,
  isSameDraft,
  readDraft,
  STARTING_DRAFT,
  type PolicyDraft,
} from "../../lib/policyPreview";
import type { CatalogItem, Policy, ProposalDetail } from "../../types";
import { Button, Field, Input, Notice, Panel } from "../ui";
import { CategoryRules } from "./CategoryRules";
import { EnvelopeTable } from "./EnvelopeTable";
import { LimitFields } from "./LimitFields";
import { PolicyPreview, previewSentence } from "./PolicyPreview";
import { SellerRules } from "./SellerRules";
import { useDraftErrors } from "./useDraftErrors";
import { VersionHistory } from "./VersionHistory";

function Section({ title, help, children }: { title: string; help: string; children: ReactNode }) {
  return (
    <section className="border-t border-line first:border-t-0 px-5 sm:px-6 py-6">
      <h2 className="text-lg font-semibold tracking-heading">{title}</h2>
      <p className="mt-1 mb-4 text-mute max-w-[70ch]">{help}</p>
      {children}
    </section>
  );
}

interface PolicyEditorProps {
  /** Null before the first policy is saved. */
  policy: Policy | null;
  versions: Policy[];
  proposals: ProposalDetail[];
  catalog: CatalogItem[];
  onSaved: (policy: Policy) => void;
  onActivated: (policy: Policy) => void;
}

/** The active policy as one form, with a preview of its effect. Give it key={policy.id}. */
export function PolicyEditor({ policy, versions, proposals, catalog, onSaved, onActivated }: PolicyEditorProps) {
  const [saved, setSaved] = useState<PolicyDraft>(() => (policy ? draftOf(policy) : STARTING_DRAFT));
  const [draft, setDraft] = useState(saved);
  const [isSaving, setIsSaving] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [resets, setResets] = useState(0);
  const formRef = useRef<HTMLFormElement>(null);
  const previewRef = useRef<HTMLDivElement>(null);

  const { policy: edited, errors } = readDraft(draft);
  const { shown, reveal, revealIn } = useDraftErrors(errors);
  const isChanged = !isSameDraft(draft, saved);
  const change = (changes: Partial<PolicyDraft>) => setDraft((current) => ({ ...current, ...changes }));

  const choices = categoryChoices(
    saved.allowed,
    saved.blocked,
    saved.envelopes.map((envelope) => envelope.category),
    proposals.flatMap((proposal) => proposal.item_snapshot.category ?? [])
  );
  const sellerNames = new Map(
    [...catalog, ...proposals.map((proposal) => proposal.item_snapshot)].map((item): [string, string] => [
      item.merchant_id,
      item.merchant_name,
    ])
  );
  const nextVersion = Math.max(0, ...versions.map((version) => version.version)) + 1;
  const sentence = isChanged ? previewSentence(edited, proposals) : null;

  const save = async (event: FormEvent) => {
    event.preventDefault();
    setSaveError(null);
    if (!edited) return revealIn(formRef.current!);
    setIsSaving(true);
    try {
      // The API activates a new version at once.
      const created = await api.createPolicy(edited);
      setSaved(draft);
      onSaved(created);
    } catch (err) {
      setSaveError(err instanceof Error && err.message ? err.message : "The policy was not saved. Try again.");
    } finally {
      setIsSaving(false);
    }
  };

  const discard = () => {
    setDraft(saved);
    setSaveError(null);
    // Also empties what was typed in the "add" fields.
    setResets(resets + 1);
  };

  return (
    <div className="space-y-6">
      <div className="grid xl:grid-cols-[minmax(0,1fr)_360px] gap-6 items-start">
        <form
          ref={formRef}
          onSubmit={save}
          onBlur={reveal}
          noValidate
          aria-label="Policy"
          // The header and the save bar stay on screen, so a focused field must not end up under them.
          className="min-w-0 [&_input]:scroll-mt-24 [&_input]:scroll-mb-40 [&_select]:scroll-mb-40 [&_button]:scroll-mb-40"
        >
          <Panel key={resets}>
            <fieldset disabled={isSaving} className="min-w-0">
              <Section title="Limits" help="Every purchase is checked against all four.">
                <LimitFields draft={draft} errors={shown} onChange={change} />
              </Section>
              <Section title="What agents may buy" help="A category with neither box ticked is denied too.">
                <CategoryRules draft={draft} errors={shown} choices={choices} onChange={change} />
              </Section>
              <Section title="Sellers" help="While this list has sellers in it, agents can buy only from them.">
                <SellerRules draft={draft} names={sellerNames} onChange={change} />
              </Section>
              <Section
                title="Trust score"
                help="Each purchase starts at 100 points. It loses some for a first purchase from the seller, a seller that is not verified, a high-risk category, or a price more than 20% above usual."
              >
                <Field id="trust" label="Lowest score for automatic approval" help="From 0 to 100. Below it, a purchase needs your approval." error={shown.trust}>
                  <Input
                    id="trust"
                    value={draft.trust}
                    inputMode="numeric"
                    autoComplete="off"
                    aria-invalid={Boolean(shown.trust)}
                    aria-describedby="trust-help"
                    onChange={(event) => change({ trust: event.target.value })}
                    className="sm:max-w-32"
                  />
                </Field>
              </Section>
              <Section title="Name and end date" help="The name tells versions apart. After the end date, every purchase is denied.">
                <div className="grid sm:grid-cols-2 gap-x-6 gap-y-5">
                  <Field id="policy-name" label="Name" error={shown.name}>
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
                  <Field id="end-date" label="Last day (optional)" help="Leave it empty for no end date." error={shown.endDate}>
                    <Input
                      id="end-date"
                      type="date"
                      value={dateField(draft.expiresAt)}
                      aria-invalid={Boolean(shown.endDate)}
                      aria-describedby="end-date-help"
                      onChange={(event) => change({ expiresAt: endOfDay(event.target.value) })}
                    />
                  </Field>
                </div>
              </Section>
              <Section
                title="Envelopes"
                help="An envelope is the budget for one category. Its limits apply together with the limits above, so the lower one counts. An automatic limit of ₹0 leaves that to the policy."
              >
                <EnvelopeTable
                  envelopes={draft.envelopes}
                  errors={shown}
                  choices={categoryChoices(choices, draft.allowed)}
                  onChange={(envelopes) => change({ envelopes })}
                />
              </Section>
            </fieldset>
          </Panel>

          {(isChanged || !policy) && (
            <div role="region" aria-label="Save the policy" className="arrive sticky bottom-3 sm:bottom-4 z-10 mt-4 rounded-lg border border-line bg-white shadow-dialog px-4 sm:px-5 py-3.5">
              {saveError && <Notice tone="bad" className="mb-3">{saveError}</Notice>}
              <div className="flex flex-wrap items-center gap-x-4 gap-y-3">
                <div className="flex-1 basis-60 min-w-0">
                  <p className="font-semibold">{isChanged ? "Unsaved changes" : "Not saved yet"}</p>
                  <p className="text-sm text-mute">Saving creates version {nextVersion} and activates it.</p>
                  {/* Wider screens show the preview next to the form */}
                  {sentence && <p className="xl:hidden mt-1 text-sm">{sentence}</p>}
                </div>
                <div className="flex gap-3">
                  {isChanged && <Button onClick={discard} disabled={isSaving}>Discard</Button>}
                  <Button look="primary" type="submit" busy={isSaving && "Saving"}>Save</Button>
                  {sentence && (
                    <Button look="quiet" className="xl:hidden !px-2" onClick={() => previewRef.current?.scrollIntoView({ block: "start" })}>
                      See preview
                    </Button>
                  )}
                </div>
              </div>
            </div>
          )}
        </form>

        <div ref={previewRef} className="min-w-0 scroll-mt-20 xl:sticky xl:top-[88px] xl:max-h-[calc(100dvh-112px)] xl:overflow-y-auto">
          <PolicyPreview policy={edited} isChanged={isChanged} proposals={proposals} />
        </div>
      </div>

      <VersionHistory policies={versions} hasUnsavedChanges={isChanged} onActivated={onActivated} />
    </div>
  );
}
