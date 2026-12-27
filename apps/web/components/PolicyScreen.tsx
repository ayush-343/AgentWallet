"use client";

import { useEffect, useRef, useState } from "react";
import { api } from "../lib/api";
import type { CatalogItem, Policy, ProposalDetail } from "../types";
import { PolicyEditor } from "./policy/PolicyEditor";
import { Notice, Panel, Skeleton } from "./ui";

interface PolicyScreenProps {
  activePolicy: Policy | null;
  allPolicies: Policy[];
  proposals: ProposalDetail[];
  isLoading: boolean;
  onPolicyUpdated: () => void;
}

function Loading() {
  return (
    <Panel aria-label="Policy" className="px-5 sm:px-6 py-6">
      <p role="status" className="sr-only">Loading the policy</p>
      <Skeleton className="h-6 w-24" />
      <div className="mt-6 grid sm:grid-cols-2 gap-6">
        {[1, 2, 3, 4].map((field) => (
          <div key={field} className="space-y-2">
            <Skeleton className="h-5 w-28" />
            <Skeleton className="h-11 w-full" />
          </div>
        ))}
      </div>
    </Panel>
  );
}

export function PolicyScreen({ activePolicy, allPolicies, proposals, isLoading, onPolicyUpdated }: PolicyScreenProps) {
  const [done, setDone] = useState<string | null>(null);
  const doneRef = useRef<HTMLDivElement>(null);
  const [catalog, setCatalog] = useState<CatalogItem[]>([]);

  // Only for the sellers' names. Without them the ids are shown.
  useEffect(() => {
    api.listCatalog().then(setCatalog, () => {});
  }, []);

  // The button that was pressed is gone, and the message is at the top of the page.
  useEffect(() => {
    if (done) doneRef.current?.focus();
  }, [done]);

  if (isLoading && !activePolicy && allPolicies.length === 0) return <Loading />;

  const finish = (message: string) => {
    setDone(message);
    onPolicyUpdated();
  };

  return (
    <>
      {done && (
        <div ref={doneRef} tabIndex={-1} className="mb-6 scroll-mt-24 rounded">
          <Notice tone="good">{done}</Notice>
        </div>
      )}
      {!activePolicy && (
        <Notice tone="waiting" className="mb-6">
          No policy is active, so agents can&apos;t buy anything. Check the values below and save them
          {allPolicies.length > 0 && ", or activate an earlier version"}.
        </Notice>
      )}
      <PolicyEditor
        key={activePolicy?.id ?? "first"}
        policy={activePolicy}
        versions={allPolicies}
        proposals={proposals}
        catalog={catalog}
        onSaved={(policy) =>
          finish(`Version ${policy.version} is saved and active.${activePolicy ? ` Version ${activePolicy.version} is still in the list of versions.` : ""}`)
        }
        onActivated={(policy) => finish(`Version ${policy.version} is active again.`)}
      />
    </>
  );
}
