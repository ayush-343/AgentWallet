"use client";

import { useEffect, useRef, useState } from "react";
import type { AgentApiKey } from "../../types";
import { CodeBlock } from "../CodeBlock";
import { Dialog } from "../Dialog";
import { Button, Notice } from "../ui";
import { ConnectTabs } from "./ConnectTabs";

/** Shows a new key, the only time it can be shown. */
export function NewKeyDialog({ agentKey, onClose }: { agentKey: AgentApiKey; onClose: () => void }) {
  const [isCopied, setIsCopied] = useState(false);
  const [isAsking, setIsAsking] = useState(false);
  const keyRef = useRef<HTMLDivElement>(null);
  const rawKey = agentKey.raw_key ?? "";

  const focusOnCopy = () => keyRef.current?.querySelector("button")?.focus();

  // Otherwise the focus starts on the Close button.
  useEffect(focusOnCopy, []);

  const markCopied = () => {
    setIsCopied(true);
    setIsAsking(false);
  };
  const close = () => (isCopied || isAsking ? onClose() : setIsAsking(true));

  return (
    <Dialog
      title={`Key for ${agentKey.name}`}
      width="max-w-2xl"
      onClose={close}
      actions={
        isAsking ? (
          <>
            <p role="alert" className="basis-full">
              You have not copied the key. Once this is closed, nobody can see it again.
            </p>
            <Button
              autoFocus
              onClick={() => {
                setIsAsking(false);
                focusOnCopy();
              }}
            >
              Go back to the key
            </Button>
            <Button look="danger" onClick={onClose}>Close without copying</Button>
          </>
        ) : (
          <Button look="primary" onClick={close}>Done</Button>
        )
      }
    >
      <Notice tone="waiting">
        Copy this key now. It will not be shown again, because AgentWallet keeps only a fingerprint of it.
      </Notice>
      <div ref={keyRef} onCopy={markCopied} className="mt-4">
        <CodeBlock label="Agent key" code={rawKey} wrap onCopied={markCopied} />
      </div>
      <h3 className="mt-7 text-lg font-semibold tracking-heading">Use the key</h3>
      <p className="mt-1 text-body">These samples already contain it. Keep them as private as the key itself.</p>
      <div className="mt-2">
        <ConnectTabs agentKey={rawKey} onCopied={markCopied} />
      </div>
    </Dialog>
  );
}
