"use client";

import { useState } from "react";
import { describeEvent } from "../../lib/audit";
import type { ActorType, AuditEvent } from "../../types";
import { Icon, type IconName } from "../icons";
import { Button } from "../ui";

const ICONS: Record<ActorType, IconName> = {
  USER: "person",
  AGENT: "model",
  POLICY_ENGINE: "shield",
  WEBHOOK: "wallet",
  SYSTEM: "code",
};

/** One step of a purchase in words, with the signed record behind it on request. */
export function HistoryEvent({ event }: { event: AuditEvent }) {
  const [isOpen, setIsOpen] = useState(false);
  const { who, title, detail } = describeEvent(event);
  const recordId = `record-${event.id}`;

  return (
    <li className="relative grid grid-cols-[32px_minmax(0,1fr)] gap-x-3.5 pb-5 last:pb-0 [&:not(:last-child)]:before:absolute [&:not(:last-child)]:before:left-[15.5px] [&:not(:last-child)]:before:top-[38px] [&:not(:last-child)]:before:bottom-1.5 [&:not(:last-child)]:before:w-px [&:not(:last-child)]:before:bg-line">
      <span className="grid size-8 place-items-center rounded-full bg-hover text-body">
        <Icon name={ICONS[event.actor_type] ?? "info"} className="size-[18px]" />
      </span>
      <div>
        <p className="flex flex-wrap justify-between gap-x-4 text-sm text-mute">
          {who}
          <time dateTime={event.created_at}>
            {new Date(event.created_at).toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "medium" })}
          </time>
        </p>
        <h4 className="mt-0.5 font-semibold break-words">{title}</h4>
        {detail && <p className="mt-0.5 text-body break-words max-w-[65ch]">{detail}</p>}
        <Button look="quiet" size="sm" className="mt-1 -ml-3" aria-expanded={isOpen} aria-controls={recordId} onClick={() => setIsOpen(!isOpen)}>
          {event.sequence === null ? "Unsigned record" : `Record ${event.sequence}`}
          <Icon name="down" className={`size-5 transition-transform ${isOpen ? "rotate-180" : ""}`} />
        </Button>
        <div id={recordId} hidden={!isOpen}>{isOpen && <SignedRecord event={event} />}</div>
      </div>
    </li>
  );
}

function SignedRecord({ event }: { event: AuditEvent }) {
  const [copied, setCopied] = useState<"Copied" | "Could not copy. Select the text instead." | null>(null);
  const json = JSON.stringify(event.payload, null, 2);
  const facts = [
    ["Type", event.event_type],
    ["Signature", event.hash],
    ["Request ID", event.correlation_id],
  ].filter(([, value]) => value);

  const copy = () =>
    navigator.clipboard.writeText(json).then(
      () => setCopied("Copied"),
      () => setCopied("Could not copy. Select the text instead.")
    );

  return (
    <div className="mt-1 rounded border border-line bg-page p-4 text-sm">
      <dl className="space-y-2">
        {facts.map(([label, value]) => (
          <div key={label} className="sm:grid sm:grid-cols-[88px_minmax(0,1fr)] sm:gap-3">
            <dt className="text-mute">{label}</dt>
            <dd className="font-mono break-all">{value}</dd>
          </div>
        ))}
      </dl>
      <pre className="mt-3 border-t border-line pt-3 font-mono whitespace-pre-wrap break-all">{json}</pre>
      <div className="mt-3 flex flex-wrap items-center gap-3">
        <Button size="sm" icon="copy" onClick={copy}>Copy JSON</Button>
        <span role="status" className="text-mute">{copied}</span>
      </div>
    </div>
  );
}
