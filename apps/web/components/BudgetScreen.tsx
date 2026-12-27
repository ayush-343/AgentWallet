"use client";

import type { BudgetState, Policy, ProposalDetail } from "../types";
import { Envelopes } from "./budget/Envelopes";
import { RecentPurchases } from "./budget/RecentPurchases";
import { TotalBudget } from "./budget/TotalBudget";
import { Empty, Panel, Skeleton } from "./ui";

interface BudgetScreenProps {
  policy: Policy | null;
  budget: BudgetState | null;
  proposals: ProposalDetail[];
  isLoading: boolean;
  onOpen: (proposal: ProposalDetail) => void;
}

function LoadingBudget() {
  return (
    <div className="space-y-6">
      <Panel className="px-5 sm:px-6 py-6 space-y-5">
        <Skeleton className="h-8 w-64 max-w-full" />
        <Skeleton className="h-4 w-full" />
        <Skeleton className="h-5 w-72 max-w-full" />
      </Panel>
      <Panel className="px-5 sm:px-6 py-6 space-y-5">
        <Skeleton className="h-6 w-32" />
        {[1, 2, 3].map((row) => <Skeleton key={row} className="h-5 w-full" />)}
      </Panel>
      <p role="status" className="sr-only">Loading the budget</p>
    </div>
  );
}

export function BudgetScreen({ policy, budget, proposals, isLoading, onOpen }: BudgetScreenProps) {
  if (isLoading && !policy) return <LoadingBudget />;

  return (
    <div className="space-y-6">
      {policy && budget ? (
        <>
          <TotalBudget budget={budget} policyName={policy.name} />
          <Envelopes envelopes={budget.envelopes ?? []} policy={policy} />
        </>
      ) : (
        <Panel>
          <Empty
            title="No active policy"
            action={
              <a href="#policy" className="inline-flex items-center min-h-10 font-semibold text-blue hover:text-blue-dark hover:underline underline-offset-4">
                Set up a policy
              </a>
            }
          >
            A budget comes from a policy. Until one is active, agents cannot buy anything.
          </Empty>
        </Panel>
      )}
      <RecentPurchases proposals={proposals} onOpen={onOpen} />
    </div>
  );
}
