"use client";

import { useState } from "react";
import { rupees } from "../../lib/rules";
import { stateLabel } from "../../lib/states";
import type { ProposalDetail } from "../../types";
import { Field, Input, Panel, StateBadge, TD, TH } from "../ui";

const FILTER_FROM = 9;

function matches({ item_snapshot: item, state }: ProposalDetail, filter: string): boolean {
  return `${item.name} ${item.merchant_name} ${stateLabel(state)}`.toLowerCase().includes(filter.trim().toLowerCase());
}

interface PurchaseListProps {
  proposals: ProposalDetail[];
  selectedId: string;
  onSelect: (id: string) => void;
}

export function PurchaseList({ proposals, selectedId, onSelect }: PurchaseListProps) {
  const [filter, setFilter] = useState("");
  const hasFilter = proposals.length >= FILTER_FROM;
  const shown = hasFilter ? proposals.filter((proposal) => matches(proposal, filter)) : proposals;

  return (
    <Panel aria-labelledby="purchases">
      <header className="flex items-baseline justify-between gap-4 px-5 sm:px-6 pt-5">
        <h2 id="purchases" className="text-lg font-semibold tracking-heading">Purchases</h2>
        <p role="status" className="text-sm text-mute">
          {shown.length === proposals.length ? proposals.length : `${shown.length} of ${proposals.length}`}
        </p>
      </header>
      {hasFilter && (
        <Field id="purchase-filter" label="Filter by item, seller or state" className="px-5 sm:px-6 pt-3">
          <Input id="purchase-filter" type="search" value={filter} onChange={(event) => setFilter(event.target.value)} />
        </Field>
      )}

      {shown.length === 0 ? (
        <p className="px-5 sm:px-6 py-8 text-mute">No purchase matches this filter.</p>
      ) : (
        <div className="mt-2 pb-2 lg:max-h-[640px] lg:overflow-y-auto">
          <table className="w-full border-collapse">
            <thead>
              <tr>
                <th scope="col" className={`${TH} pl-5 sm:pl-6`}>Purchase</th>
                <th scope="col" className={`${TH} !text-right !pr-5 sm:!pr-6`}>Amount and state</th>
              </tr>
            </thead>
            <tbody>
              {shown.map((proposal) => {
                const isSelected = proposal.id === selectedId;
                return (
                  <tr key={proposal.id} className={`relative transition-colors duration-150 ${isSelected ? "bg-blue-tint" : "hover:bg-hover"}`}>
                    <td className={`${TD} pl-5 sm:pl-6`}>
                      {/* Its ::after covers the row, so the whole row can be pressed */}
                      <button
                        type="button"
                        onClick={() => onSelect(proposal.id)}
                        aria-current={isSelected || undefined}
                        className={`text-left font-medium break-words after:absolute after:inset-0 focus-visible:outline-none focus-visible:after:outline focus-visible:after:outline-2 focus-visible:after:-outline-offset-2 focus-visible:after:outline-blue ${isSelected ? "text-blue-dark" : "text-ink"}`}
                      >
                        {proposal.quantity > 1 && `${proposal.quantity} × `}
                        {proposal.item_snapshot.name}
                      </button>
                      <time dateTime={proposal.created_at} className="block mt-0.5 text-sm text-mute">
                        {new Date(proposal.created_at).toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" })}
                      </time>
                    </td>
                    <td className={`${TD} text-right !pr-5 sm:!pr-6`}>
                      <span className="block mb-1 font-semibold text-ink">{rupees(proposal.amount_paise)}</span>
                      <StateBadge state={proposal.state} />
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </Panel>
  );
}
