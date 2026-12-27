"use client";

import { useState } from "react";
import { previewPolicy, type PolicyInput, type PreviewChange } from "../../lib/policyPreview";
import { describeRule, rupees } from "../../lib/rules";
import type { Tone } from "../../lib/states";
import type { PolicyDecision, ProposalDetail } from "../../types";
import { Badge, Button, Panel, TD, TH } from "../ui";

const DECISIONS: Record<PolicyDecision, [label: string, tone: Tone]> = {
  APPROVE: ["Automatic", "good"],
  REQUIRE_APPROVAL: ["Needs you", "waiting"],
  DENY: ["Denied", "bad"],
};
const SHORT = 5;

/** One sentence about what the edited policy changes. Null while the form can't be read. */
export function previewSentence(policy: PolicyInput | null, proposals: ProposalDetail[]): string | null {
  if (!policy) return null;
  const { checked, changes } = previewPolicy(policy, proposals);
  if (checked === 0) return null;
  const last = checked === 1 ? "your last purchase" : `your last ${checked} purchases`;
  if (changes.length === 0) {
    return checked === 1
      ? "With these limits, your last purchase would be decided the same way."
      : `With these limits, all of ${last} would be decided the same way.`;
  }
  return checked === 1
    ? "With these limits, your last purchase would be decided differently."
    : `With these limits, ${changes.length} of ${last} would be decided differently.`;
}

function Decided({ decision }: { decision: PolicyDecision }) {
  const [label, tone] = DECISIONS[decision];
  return <Badge tone={tone}>{label}</Badge>;
}

/** One purchase: what changes, and under it the rule that makes the difference. */
function Change({ change: { proposal, then, now, rules } }: { change: PreviewChange }) {
  const [first, ...others] = rules.map(describeRule);
  return (
    <tbody>
      <tr>
        <th scope="rowgroup" className={`${TD} !pb-0 text-left font-normal`}>
          <span className="block font-medium text-ink break-words">
            {proposal.quantity > 1 && `${proposal.quantity} × `}
            {proposal.item_snapshot.name}
          </span>
          <span className="block font-semibold text-ink">{rupees(proposal.amount_paise)}</span>
        </th>
        <td className={`${TD} !pb-0 !pr-2`}><Decided decision={then} /></td>
        <td className={`${TD} !pb-0 !pr-0`}><Decided decision={now} /></td>
      </tr>
      <tr>
        <td colSpan={3} className="pt-1 pb-3.5 text-sm text-mute">
          {first && <p className="break-words">{first.title}{first.detail && `: ${first.detail}`}</p>}
          {others.length > 0 && <p>Also: {others.map(({ title }) => title).join(", ")}</p>}
        </td>
      </tr>
    </tbody>
  );
}

interface PolicyPreviewProps {
  /** The policy in the form. Null while a field has a mistake. */
  policy: PolicyInput | null;
  isChanged: boolean;
  proposals: ProposalDetail[];
}

/** What the edited policy would have done to the last purchases, before it is saved. */
export function PolicyPreview({ policy, isChanged, proposals }: PolicyPreviewProps) {
  const [showAll, setShowAll] = useState(false);
  const hasPurchases = proposals.some((proposal) => proposal.evaluation);
  const changes = policy && isChanged ? previewPolicy(policy, proposals).changes : [];
  const shown = showAll ? changes : changes.slice(0, SHORT);

  let message = previewSentence(policy, proposals);
  if (!hasPurchases) {
    message = "No purchases yet. Once an agent has asked for something, this shows how a change to the policy would have decided it.";
  } else if (!isChanged) {
    message = "Change a limit, a category or a seller to see which of your last purchases would be decided differently.";
  } else if (!policy) {
    message = "One of the values can't be saved yet. Correct it to see the preview.";
  }

  return (
    <Panel aria-labelledby="policy-preview" className="px-5 pt-5 pb-5">
      <h2 id="policy-preview" className="text-lg font-semibold tracking-heading">Preview</h2>
      <p aria-live="polite" className={`mt-1 max-w-[65ch] ${changes.length > 0 ? "font-medium text-ink" : "text-body"}`}>{message}</p>
      {changes.length > 0 && (
        <table className="mt-3 w-full border-collapse border-b border-line">
          <thead>
            <tr>
              <th scope="col" className={TH}>Purchase</th>
              <th scope="col" className={`${TH} !pr-2 w-[96px]`}>Then</th>
              <th scope="col" className={`${TH} !pr-0 w-[88px]`}>Now</th>
            </tr>
          </thead>
          {shown.map((change) => <Change key={change.proposal.id} change={change} />)}
        </table>
      )}
      {changes.length > SHORT && (
        <Button look="quiet" size="sm" className="mt-1 -ml-3" aria-expanded={showAll} onClick={() => setShowAll(!showAll)}>
          {showAll ? "Show fewer" : `Show all ${changes.length}`}
        </Button>
      )}
      {isChanged && policy && hasPurchases && (
        <p className="mt-3 text-sm text-mute max-w-[65ch]">
          Budgets left at the time are not recalculated. The daily limit, trust score, usual price and new seller
          checks also keep the result they had.
        </p>
      )}
    </Panel>
  );
}
