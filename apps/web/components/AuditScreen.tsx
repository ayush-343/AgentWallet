"use client";

import { useRef, useState } from "react";
import type { ProposalDetail } from "../types";
import { CheckLog } from "./audit/CheckLog";
import { History } from "./audit/History";
import { PurchaseList } from "./audit/PurchaseList";
import { Button, Empty, Panel, Skeleton } from "./ui";

interface AuditScreenProps {
  proposals: ProposalDetail[];
  isLoading: boolean;
  onOpen: (proposal: ProposalDetail) => void;
}

function bringIntoView(element: HTMLElement | null) {
  element?.focus({ preventScroll: true });
  element?.scrollIntoView();
}

const PLACE = "min-w-0 scroll-mt-20 focus-visible:outline-none";

export function AuditScreen({ proposals, isLoading, onOpen }: AuditScreenProps) {
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const listRef = useRef<HTMLDivElement>(null);
  const historyRef = useRef<HTMLDivElement>(null);
  const selected = proposals.find(({ id }) => id === selectedId) ?? proposals[0];

  const select = (id: string) => {
    setSelectedId(id);
    // In one column the history is below the list, out of sight
    if (window.matchMedia("(max-width: 1023px)").matches) bringIntoView(historyRef.current);
  };

  return (
    <div className="space-y-6">
      <CheckLog />
      {selected ? (
        <div className="grid items-start gap-6 lg:grid-cols-12">
          <div ref={listRef} tabIndex={-1} role="group" aria-label="All purchases" className={`${PLACE} lg:col-span-5`}>
            <PurchaseList proposals={proposals} selectedId={selected.id} onSelect={select} />
          </div>
          <div ref={historyRef} tabIndex={-1} role="group" aria-label="History of the chosen purchase" className={`${PLACE} lg:col-span-7`}>
            <History key={selected.id} proposal={selected} onOpen={() => onOpen(selected)} />
            <Button className="mt-4 w-full lg:hidden" onClick={() => bringIntoView(listRef.current)}>Back to all purchases</Button>
          </div>
        </div>
      ) : isLoading ? (
        <Panel aria-label="Purchases" aria-busy="true" className="p-6 space-y-4">
          <Skeleton />
          <Skeleton className="h-5 w-full" />
          <Skeleton className="h-5 w-full" />
        </Panel>
      ) : (
        <Panel aria-label="Purchases">
          <Empty title="No purchases yet">When an agent asks to buy something, every step of it is recorded and listed here.</Empty>
        </Panel>
      )}
    </div>
  );
}
