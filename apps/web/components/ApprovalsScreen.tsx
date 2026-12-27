"use client";

import { useEffect, useRef, useState } from "react";
import { flushSync } from "react-dom";
import { decidedByOwner, waitingFor, waitingPurchases, withUpdate } from "../lib/approvals";
import { rupees } from "../lib/rules";
import { ownNote, verdict } from "../lib/verdict";
import type { BudgetState, ProposalDetail } from "../types";
import { Decision } from "./Decision";
import { Badge, Button, Empty, Notice, Panel, Skeleton, TD, TH } from "./ui";

interface ApprovalsScreenProps {
  proposals: ProposalDetail[];
  budget: BudgetState | null;
  isLoading: boolean;
  onChanged: () => void;
}

const DECIDED_SHOWN = 10;

const purchases = (count: number) => `${count} ${count === 1 ? "purchase" : "purchases"}`;
const itemName = ({ quantity, item_snapshot }: ProposalDetail) =>
  `${quantity > 1 ? `${quantity} × ` : ""}${item_snapshot.name}`;

/** The current time, new every minute, so that waiting times stay true. */
function useNow(): number {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 60_000);
    return () => clearInterval(timer);
  }, []);
  return now;
}

interface WaitingListProps {
  waiting: ProposalDetail[];
  selectedId: string | undefined;
  onSelect: (id: string) => void;
}

function WaitingList({ waiting, selectedId, onSelect }: WaitingListProps) {
  const now = useNow();
  return (
    <Panel aria-labelledby="waiting" className="overflow-hidden">
      <div className="px-5 py-4">
        <h2 id="waiting" className="text-lg font-semibold tracking-heading">Waiting for you</h2>
        <p className="mt-0.5 text-mute">
          {waiting.length === 0 ? "Nothing else is waiting." : `${purchases(waiting.length)}, oldest first`}
        </p>
      </div>
      {waiting.length > 0 && (
        <ul>
          {waiting.map((proposal) => {
            const isSelected = proposal.id === selectedId;
            return (
              <li key={proposal.id} className="border-t border-line">
                <button
                  type="button"
                  aria-current={isSelected || undefined}
                  onClick={() => onSelect(proposal.id)}
                  className={`block w-full px-5 py-3.5 text-left transition-colors focus-visible:[outline-offset:-2px] ${isSelected ? "bg-blue-tint" : "hover:bg-hover"}`}
                >
                  <span className="flex items-baseline justify-between gap-4">
                    <span className="min-w-0 break-words font-medium">{itemName(proposal)}</span>
                    <span className="font-semibold">{rupees(proposal.amount_paise)}</span>
                  </span>
                  <span className="mt-0.5 block text-sm text-mute">{proposal.item_snapshot.merchant_name}</span>
                  <span className="mt-1.5 block text-sm text-body">{verdict(proposal).reasons[0]}</span>
                  <span className="mt-1.5 block text-sm text-mute">Waiting {waitingFor(proposal.created_at, now)}</span>
                </button>
              </li>
            );
          })}
        </ul>
      )}
    </Panel>
  );
}

function DecidedTable({ decided, onSelect }: { decided: ProposalDetail[]; onSelect: (id: string) => void }) {
  return (
    <Panel aria-labelledby="decided" className="px-5 sm:px-6 pt-5 pb-2">
      <h2 id="decided" className="text-lg font-semibold tracking-heading">Decided by you</h2>
      <table className="mt-1 w-full border-collapse">
        <thead>
          <tr>
            <th scope="col" className={TH}>Item</th>
            <th scope="col" className={`${TH} !text-right !pr-0 md:!pr-8`}>Amount</th>
            <th scope="col" className={`${TH} hidden md:table-cell`}>Your decision</th>
            <th scope="col" className={`${TH} hidden md:table-cell`}>Note</th>
            <th scope="col" className={`${TH} hidden md:table-cell !pr-0`}>When</th>
          </tr>
        </thead>
        <tbody>
          {decided.map((proposal) => {
            const { decision, decided_at } = proposal.approval!;
            const reason = ownNote(proposal.approval!.reason);
            const when = new Date(decided_at).toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" });
            const badge = decision === "APPROVED" ? <Badge tone="good">Approved</Badge> : <Badge tone="bad">Rejected</Badge>;
            return (
              <tr key={proposal.id}>
                <td className={TD}>
                  <button
                    type="button"
                    onClick={() => onSelect(proposal.id)}
                    className="-my-2.5 py-2.5 text-left font-medium text-blue hover:text-blue-dark hover:underline underline-offset-4 break-words"
                  >
                    {itemName(proposal)}
                  </button>
                  <div className="md:hidden mt-1 text-sm text-mute break-words">
                    {reason && <p>{reason}</p>}
                    <p>{when}</p>
                  </div>
                </td>
                <td className={`${TD} text-right !pr-0 md:!pr-8 whitespace-nowrap`}>
                  <span className="font-semibold text-ink">{rupees(proposal.amount_paise)}</span>
                  <div className="md:hidden mt-1.5">{badge}</div>
                </td>
                <td className={`${TD} hidden md:table-cell`}>{badge}</td>
                <td className={`${TD} hidden md:table-cell break-words max-w-[40ch]`}>{reason || "No note"}</td>
                <td className={`${TD} hidden md:table-cell !pr-0 whitespace-nowrap`}>{when}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </Panel>
  );
}

export function ApprovalsScreen({ proposals, budget, isLoading, onChanged }: ApprovalsScreenProps) {
  const [selectedId, setSelectedId] = useState<string>();
  // What the API said after the last action, until the reloaded list says the same
  const [updated, setUpdated] = useState<ProposalDetail | null>(null);
  const listRef = useRef<HTMLDivElement>(null);
  const decisionRef = useRef<HTMLDivElement>(null);

  const current = withUpdate(proposals, updated);
  const waiting = waitingPurchases(current);
  const decided = decidedByOwner(current).slice(0, DECIDED_SHOWN);
  const selected = current.find(({ id }) => id === selectedId) ?? waiting[0];
  // Hold on to the first one, so a reload never swaps the purchase under the owner's pointer
  if (selected && selected.id !== selectedId) setSelectedId(selected.id);

  /** Beside the list the decision is already in view. Under it, or from elsewhere, the page goes to it. */
  const select = (id: string, isFromList: boolean) => {
    flushSync(() => setSelectedId(id));
    const list = listRef.current?.getBoundingClientRect();
    const decision = decisionRef.current?.getBoundingClientRect();
    if (!list || !decision) return;
    const isBesideList = decision.top < list.bottom;
    if (isFromList && isBesideList) return;
    decisionRef.current?.scrollIntoView();
    decisionRef.current?.focus({ preventScroll: true });
  };

  const handleChanged = (proposal: ProposalDetail) => {
    setUpdated(proposal);
    // The button that was pressed is gone, so the keyboard focus goes to the result
    decisionRef.current?.focus({ preventScroll: true });
    onChanged();
  };

  if (isLoading && proposals.length === 0) {
    return (
      <Panel className="px-5 sm:px-6 py-6 space-y-5">
        <Skeleton className="h-6 w-40" />
        {[1, 2, 3].map((row) => <Skeleton key={row} className="h-5 w-full" />)}
        <p role="status" className="sr-only">Loading purchases</p>
      </Panel>
    );
  }

  return (
    <div className="space-y-6">
      {selected ? (
        <div className="grid items-start gap-6 xl:grid-cols-[360px_minmax(0,1fr)]">
          <div ref={listRef} className="min-w-0">
            <WaitingList waiting={waiting} selectedId={selected.id} onSelect={(id) => select(id, true)} />
          </div>
          <div
            ref={decisionRef}
            tabIndex={-1}
            role="group"
            aria-label={`Decision about ${itemName(selected)}`}
            className="min-w-0 space-y-4 scroll-mt-20 rounded-lg"
          >
            <Decision key={selected.id} proposal={selected} budget={budget} onChanged={handleChanged} />
            {selected.state !== "PENDING_APPROVAL" && waiting.length > 0 && (
              <Notice action={<Button onClick={() => select(waiting[0].id, false)}>Next purchase</Button>}>
                {purchases(waiting.length)} still {waiting.length === 1 ? "waits" : "wait"} for your decision.
              </Notice>
            )}
          </div>
        </div>
      ) : (
        <Panel>
          <Empty title="Nothing is waiting for you">
            A purchase appears here when the policy leaves the decision to a person, for example when it costs more than
            the automatic limit.
          </Empty>
        </Panel>
      )}
      {decided.length > 0 && <DecidedTable decided={decided} onSelect={(id) => select(id, false)} />}
    </div>
  );
}
