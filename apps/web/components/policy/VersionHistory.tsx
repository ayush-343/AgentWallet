"use client";

import { useState } from "react";
import { api } from "../../lib/api";
import { shortDate } from "../../lib/keys";
import { rupees } from "../../lib/rules";
import type { Policy, PolicyStatus } from "../../types";
import { Dialog } from "../Dialog";
import { Badge, Button, Notice, Panel, TD, TH } from "../ui";

const STATUS: Record<PolicyStatus, string> = {
  DRAFT: "Draft",
  ACTIVE: "Active",
  ARCHIVED: "Archived",
  EXPIRED: "Expired",
};
const LIMITS = [
  ["Total", "total_limit_paise", ""],
  ["Per day", "daily_limit_paise", "hidden xl:table-cell"],
  ["Per purchase", "per_transaction_limit_paise", "hidden md:table-cell"],
  ["Automatic up to", "approval_threshold_paise", "hidden md:table-cell"],
] as const;

interface VersionHistoryProps {
  /** Newest first, as the API returns them. */
  policies: Policy[];
  hasUnsavedChanges: boolean;
  onActivated: (policy: Policy) => void;
}

export function VersionHistory({ policies, hasUnsavedChanges, onActivated }: VersionHistoryProps) {
  const [chosen, setChosen] = useState<Policy | null>(null);

  return (
    <Panel aria-labelledby="versions" className="px-5 sm:px-6 pt-5 pb-3">
      <h2 id="versions" className="text-lg font-semibold tracking-heading">Versions</h2>
      <p className="mt-1 mb-2 text-mute max-w-[75ch]">Every saved policy stays here. One is active at a time.</p>
      {policies.length === 0 ? (
        <p className="border-t border-line py-5 text-mute">No versions yet. The first policy you save becomes version 1.</p>
      ) : (
        <table className="w-full border-collapse">
          <thead>
            <tr>
              <th scope="col" className={TH}>Version</th>
              <th scope="col" className={`${TH} hidden sm:table-cell`}>Status</th>
              <th scope="col" className={`${TH} hidden lg:table-cell`}>Created</th>
              {LIMITS.map(([title, , hiding]) => (
                <th key={title} scope="col" className={`${TH} !text-right ${hiding}`}>{title}</th>
              ))}
              <th scope="col" className="sm:w-24"><span className="sr-only">Activate</span></th>
            </tr>
          </thead>
          <tbody>
            {policies.map((policy) => {
              const badge = <Badge tone={policy.status === "ACTIVE" ? "good" : "neutral"}>{STATUS[policy.status]}</Badge>;
              return (
                <tr key={policy.id}>
                  <th scope="row" className={`${TD} text-left font-normal break-words`}>
                    <span className="block font-medium text-ink">Version {policy.version}</span>
                    <span className="block text-sm text-mute">{policy.name}</span>
                    <span className="lg:hidden block text-sm text-mute">{shortDate(policy.created_at)}</span>
                    <span className="sm:hidden block mt-1.5">{badge}</span>
                  </th>
                  <td className={`${TD} hidden sm:table-cell`}>{badge}</td>
                  <td className={`${TD} hidden lg:table-cell whitespace-nowrap`}>{shortDate(policy.created_at)}</td>
                  {LIMITS.map(([title, field, hiding]) => (
                    <td key={title} className={`${TD} text-right whitespace-nowrap ${hiding}`}>{rupees(policy[field])}</td>
                  ))}
                  <td className={`${TD} !pr-0 !py-2 text-right`}>
                    {policy.status !== "ACTIVE" && (
                      <Button size="sm" onClick={() => setChosen(policy)}>
                        Activate<span className="sr-only"> version {policy.version}</span>
                      </Button>
                    )}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      )}
      {chosen && (
        <ActivateDialog
          policy={chosen}
          current={policies.find((policy) => policy.status === "ACTIVE")}
          hasUnsavedChanges={hasUnsavedChanges}
          onClose={() => setChosen(null)}
          onActivated={(policy) => {
            setChosen(null);
            onActivated(policy);
          }}
        />
      )}
    </Panel>
  );
}

interface ActivateDialogProps {
  policy: Policy;
  current?: Policy;
  hasUnsavedChanges: boolean;
  onClose: () => void;
  onActivated: (policy: Policy) => void;
}

function ActivateDialog({ policy, current, hasUnsavedChanges, onClose, onActivated }: ActivateDialogProps) {
  const [isBusy, setIsBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [openedAt] = useState(() => new Date());
  const hasEnded = policy.expires_at !== null && new Date(policy.expires_at) < openedAt;

  const activate = async () => {
    setIsBusy(true);
    setError(null);
    try {
      onActivated(await api.activatePolicy(policy.id));
    } catch (err) {
      setError(err instanceof Error && err.message ? err.message : "The version was not activated. Try again.");
      setIsBusy(false);
    }
  };

  return (
    <Dialog
      title={`Activate version ${policy.version}?`}
      onClose={() => !isBusy && onClose()}
      actions={
        <>
          <Button look="primary" onClick={activate} busy={isBusy && "Activating"}>Activate version {policy.version}</Button>
          <Button onClick={onClose} disabled={isBusy}>Cancel</Button>
        </>
      }
    >
      <div className="space-y-3">
        <p>
          New purchases are then checked against “{policy.name}”: {rupees(policy.total_limit_paise)} in total,{" "}
          {rupees(policy.per_transaction_limit_paise)} per purchase, automatic up to {rupees(policy.approval_threshold_paise)}.
        </p>
        <p>
          Money already spent or held still counts.
          {current && ` Version ${current.version} is archived, and you can activate it again.`}
        </p>
        {hasEnded && (
          <Notice tone="waiting">This version ended on {shortDate(policy.expires_at!)}, so it would deny every purchase.</Notice>
        )}
        {hasUnsavedChanges && <Notice tone="waiting">Your unsaved changes will be lost.</Notice>}
        {error && <Notice tone="bad">{error}</Notice>}
      </div>
    </Dialog>
  );
}
