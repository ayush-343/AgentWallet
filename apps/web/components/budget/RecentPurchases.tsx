"use client";

import { useState } from "react";
import { rupees } from "../../lib/rules";
import type { ProposalDetail } from "../../types";
import { Button, Empty, Panel, StateBadge, TD, TH } from "../ui";

const SHORT = 10;
/** The API returns at most this many, so more may exist. */
const API_PAGE = 50;

const time = (iso: string) => new Date(iso).toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" });

interface RecentPurchasesProps {
  /** Newest first, as the API returns them. */
  proposals: ProposalDetail[];
  onOpen: (proposal: ProposalDetail) => void;
}

export function RecentPurchases({ proposals, onOpen }: RecentPurchasesProps) {
  const [showAll, setShowAll] = useState(false);
  const shown = showAll ? proposals : proposals.slice(0, SHORT);

  return (
    <Panel aria-labelledby="recent-purchases" className="px-5 sm:px-6 pt-5 pb-3">
      <h2 id="recent-purchases" className="text-lg font-semibold tracking-heading">Recent purchases</h2>
      {proposals.length === 0 ? (
        <Empty
          title="No purchases yet"
          action={
            <a href="#buy" className="inline-flex items-center min-h-10 font-semibold text-blue hover:text-blue-dark hover:underline underline-offset-4">
              Ask the agent to buy something
            </a>
          }
        >
          Each purchase that an agent proposes is listed here with its amount and what was decided.
        </Empty>
      ) : (
        <table className="mt-1 w-full border-collapse">
          <thead>
            <tr>
              <th scope="col" className={TH}>Item</th>
              <th scope="col" className={`${TH} hidden md:table-cell`}>Seller</th>
              <th scope="col" className={`${TH} !text-right !pr-0 md:!pr-8`}>Amount</th>
              <th scope="col" className={`${TH} hidden md:table-cell`}>State</th>
              <th scope="col" className={`${TH} hidden md:table-cell !pr-0`}>Time</th>
            </tr>
          </thead>
          <tbody>
            {shown.map((proposal) => (
              <tr key={proposal.id}>
                <td className={TD}>
                  <button
                    type="button"
                    onClick={() => onOpen(proposal)}
                    className="-my-2.5 py-2.5 text-left font-medium text-blue hover:text-blue-dark hover:underline underline-offset-4 break-words"
                  >
                    {proposal.quantity > 1 && `${proposal.quantity} × `}
                    {proposal.item_snapshot.name}
                  </button>
                  <div className="md:hidden mt-1 text-sm text-mute">
                    <p>{proposal.item_snapshot.merchant_name}</p>
                    <p>{time(proposal.created_at)}</p>
                  </div>
                </td>
                <td className={`${TD} hidden md:table-cell break-words`}>{proposal.item_snapshot.merchant_name}</td>
                <td className={`${TD} text-right !pr-0 md:!pr-8 whitespace-nowrap`}>
                  <span className="font-semibold text-ink">{rupees(proposal.amount_paise)}</span>
                  <div className="md:hidden mt-1.5"><StateBadge state={proposal.state} /></div>
                </td>
                <td className={`${TD} hidden md:table-cell`}><StateBadge state={proposal.state} /></td>
                <td className={`${TD} hidden md:table-cell !pr-0 whitespace-nowrap`}>{time(proposal.created_at)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {proposals.length > SHORT && (
        <Button look="quiet" size="sm" className="mt-1 -ml-3" aria-expanded={showAll} onClick={() => setShowAll(!showAll)}>
          {showAll ? "Show fewer" : `Show ${proposals.length < API_PAGE ? "all" : "the latest"} ${proposals.length}`}
        </Button>
      )}
    </Panel>
  );
}
