"use client";

import { useState } from "react";
import type { AgentApiKey } from "../../types";
import { Dialog } from "../Dialog";
import { Button, Notice } from "../ui";

interface RevokeKeyDialogProps {
  agentKey: AgentApiKey;
  onRevoke: () => Promise<void>;
  onClose: () => void;
}

export function RevokeKeyDialog({ agentKey, onRevoke, onClose }: RevokeKeyDialogProps) {
  const [isRevoking, setIsRevoking] = useState(false);
  const [failure, setFailure] = useState<string | null>(null);

  const revoke = async () => {
    setIsRevoking(true);
    setFailure(null);
    try {
      await onRevoke();
      onClose();
    } catch (err) {
      setFailure(err instanceof Error ? err.message : "Try again.");
      setIsRevoking(false);
    }
  };

  return (
    <Dialog
      title="Revoke this key?"
      onClose={onClose}
      actions={
        <>
          <Button look="danger" onClick={revoke} busy={isRevoking && "Revoking"}>Revoke the key</Button>
          <Button onClick={onClose} disabled={isRevoking}>Keep the key</Button>
        </>
      }
    >
      <p className="break-words">
        <strong className="font-semibold">{agentKey.name}</strong> stops working at once. Every request it makes
        with this key is refused: it can no longer search, ask to buy, or pay.
      </p>
      <p className="mt-3 text-body">
        Its earlier purchases stay in your records, and you can still pay the approved ones yourself. A revoked key
        cannot be turned on again.
      </p>
      {failure && <Notice tone="bad" className="mt-4">The key was not revoked. {failure}</Notice>}
    </Dialog>
  );
}
