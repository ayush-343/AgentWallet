"use client";

import { useEffect, useRef, useState } from "react";
import type { CreateAgentKeyInput } from "../lib/api";
import type { AgentApiKey } from "../types";
import { CreateKeyDialog } from "./keys/CreateKeyDialog";
import { KeysList } from "./keys/KeysList";
import { NewKeyDialog } from "./keys/NewKeyDialog";
import { RevokeKeyDialog } from "./keys/RevokeKeyDialog";
import { Button, Empty, Notice, Panel, Skeleton } from "./ui";

interface KeysScreenProps {
  agentKeys: AgentApiKey[];
  isLoading: boolean;
  onCreateKey: (payload: CreateAgentKeyInput) => Promise<AgentApiKey>;
  onRevokeKey: (keyId: string) => Promise<void>;
}

export function KeysScreen({ agentKeys, isLoading, onCreateKey, onRevokeKey }: KeysScreenProps) {
  const [isCreating, setIsCreating] = useState(false);
  const [newKey, setNewKey] = useState<AgentApiKey | null>(null);
  const [asking, setAsking] = useState<AgentApiKey | null>(null);
  const [revokedId, setRevokedId] = useState<string | null>(null);
  const headingRef = useRef<HTMLHeadingElement>(null);

  // Read from the list, so it is only said when the API has really revoked the key.
  const revoked = agentKeys.find((key) => key.id === revokedId && !key.is_active);
  const isFirstLoad = isLoading && agentKeys.length === 0;

  // The Revoke button that had the focus is gone.
  useEffect(() => {
    if (revoked) headingRef.current?.focus();
  }, [revoked]);

  const createButton = (
    <Button
      look="primary"
      icon="plus"
      onClick={() => {
        setRevokedId(null);
        setIsCreating(true);
      }}
    >
      Create a key
    </Button>
  );

  return (
    <Panel aria-labelledby="keys-title">
      <div className="flex flex-wrap items-start justify-between gap-x-8 gap-y-4 px-4 sm:px-6 pt-5 pb-4">
        <div className="flex-1 basis-80 min-w-0">
          <h2 id="keys-title" ref={headingRef} tabIndex={-1} className="text-lg font-semibold tracking-heading">
            Keys for your agents
          </h2>
          <p className="mt-1 max-w-[75ch] text-mute">
            Each agent buys with its own key, inside the key&apos;s categories and limit and your policy. A key
            never shows an agent your card details, and it cannot approve purchases or change limits.
          </p>
        </div>
        {agentKeys.length > 0 && createButton}
      </div>

      <div className="px-4 sm:px-6 pb-2">
        {revoked && (
          <Notice tone="good" className="mb-4">
            {revoked.name} is revoked. Requests with its key are now refused.
          </Notice>
        )}
        {isFirstLoad ? (
          <div role="status" className="pb-4">
            <span className="sr-only">Loading the keys</span>
            {[1, 2, 3].map((row) => (
              <div key={row} className="flex items-center justify-between gap-6 py-5 border-t border-line">
                <Skeleton className="h-5 w-56" />
                <Skeleton className="hidden sm:block h-5 w-40" />
                <Skeleton className="h-5 w-16" />
              </div>
            ))}
          </div>
        ) : agentKeys.length === 0 ? (
          <Empty title="No agent has a key yet" action={createButton}>
            An agent needs a key before it can ask to buy. You choose what the key may buy and the most it may
            spend per purchase, and you can revoke it at any time.
          </Empty>
        ) : (
          <KeysList agentKeys={agentKeys} onRevoke={setAsking} />
        )}
      </div>

      {isCreating && (
        <CreateKeyDialog
          onCreateKey={onCreateKey}
          onCreated={(key) => {
            setIsCreating(false);
            setNewKey(key);
          }}
          onClose={() => setIsCreating(false)}
        />
      )}
      {newKey && <NewKeyDialog agentKey={newKey} onClose={() => setNewKey(null)} />}
      {asking && (
        <RevokeKeyDialog
          key={asking.id}
          agentKey={asking}
          onRevoke={async () => {
            await onRevokeKey(asking.id);
            setRevokedId(asking.id);
          }}
          onClose={() => setAsking(null)}
        />
      )}
    </Panel>
  );
}
