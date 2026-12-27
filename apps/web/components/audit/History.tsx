"use client";

import { useEffect, useState } from "react";
import { api } from "../../lib/api";
import { rupees } from "../../lib/rules";
import type { AuditEvent, ProposalDetail } from "../../types";
import { Button, Notice, Panel, Skeleton, StateBadge } from "../ui";
import { HistoryEvent } from "./HistoryEvent";

interface HistoryProps {
  proposal: ProposalDetail;
  onOpen: () => void;
}

/** Every record about one purchase, oldest first. Give it key={proposal.id}. */
export function History({ proposal, onOpen }: HistoryProps) {
  const [events, setEvents] = useState<AuditEvent[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    // Ignore a slow reply after another purchase was chosen
    let isCurrent = true;
    api
      .getProposalAudit(proposal.id)
      .then((loaded) => {
        if (!isCurrent) return;
        setEvents(loaded);
        setError(null);
      })
      .catch((err: Error) => isCurrent && setError(err.message || "The history could not be loaded."));
    return () => {
      isCurrent = false;
    };
  }, [proposal.id, proposal.state, attempt]);

  return (
    <Panel aria-labelledby="history">
      <header className="flex flex-wrap items-start justify-between gap-x-6 gap-y-4 border-b border-line px-5 sm:px-6 py-5">
        <div className="min-w-0 flex-1 basis-60">
          <h2 id="history" className="text-lg font-semibold tracking-heading break-words">
            {proposal.quantity > 1 && `${proposal.quantity} × `}
            {proposal.item_snapshot.name}
          </h2>
          <p className="mt-0.5 text-mute">from {proposal.item_snapshot.merchant_name}</p>
          <p className="mt-2 flex flex-wrap items-center gap-3">
            <span className="text-xl font-semibold tracking-heading">{rupees(proposal.amount_paise)}</span>
            <StateBadge state={proposal.state} />
          </p>
        </div>
        <Button onClick={onOpen}>Open the purchase</Button>
      </header>

      <div className="px-5 sm:px-6 py-5">
        <h3 className="font-semibold">What happened</h3>
        <p role="status" className="mt-0.5 text-sm text-mute">
          {events
            ? events.length === 0
              ? "This purchase has no records"
              : `${events.length} ${events.length === 1 ? "record" : "records"}, oldest first`
            : !error && "Loading the records"}
        </p>
        {error && (
          <Notice tone="bad" className="mt-4" action={<Button size="sm" onClick={() => setAttempt(attempt + 1)}>Try again</Button>}>
            {error}
          </Notice>
        )}
        {events ? (
          <ol className="mt-5">{events.map((event) => <HistoryEvent key={event.id} event={event} />)}</ol>
        ) : (
          !error && (
            <div className="mt-5 space-y-6">
              {[0, 1, 2].map((row) => (
                <div key={row} className="space-y-2">
                  <Skeleton className="h-4 w-24" />
                  <Skeleton className="h-5 w-64 max-w-full" />
                </div>
              ))}
            </div>
          )
        )}
      </div>
    </Panel>
  );
}
