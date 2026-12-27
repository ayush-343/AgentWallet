"use client";

import type { FormEvent, KeyboardEvent, RefObject } from "react";
import { modelLabel } from "../../lib/buy";
import type { AgentApiKey, ModelOption, ModelProvider } from "../../types";
import { Button, Field, Panel, Select, Textarea } from "../ui";

interface RequestFormProps {
  formRef: RefObject<HTMLFormElement | null>;
  text: string;
  onText: (text: string) => void;
  /** Null until the API has answered. */
  models: ModelOption[] | null;
  provider: ModelProvider | undefined;
  onProvider: (provider: ModelProvider) => void;
  agentKeys: AgentApiKey[];
  keyId: string;
  onKeyId: (keyId: string) => void;
  canAsk: boolean;
  onAsk: (text: string) => void;
}

export function RequestForm({ formRef, text, onText, models, provider, onProvider, agentKeys, keyId, onKeyId, canAsk, onAsk }: RequestFormProps) {
  const note = models?.find((option) => option.provider === provider)?.note;

  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (canAsk && text.trim()) onAsk(text);
  };
  const submitOnShortcut = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key === "Enter" && (event.metaKey || event.ctrlKey)) event.currentTarget.form?.requestSubmit();
  };

  return (
    <Panel aria-label="Request">
      <form ref={formRef} onSubmit={submit} className="p-5 space-y-4">
        <Field id="request" label={<span className="text-lg font-semibold tracking-heading">What should the agent buy?</span>}>
          <Textarea
            id="request"
            rows={2}
            value={text}
            onChange={(event) => onText(event.target.value)}
            onKeyDown={submitOnShortcut}
            placeholder="For example: 3 USB-C hubs for the new laptops, at most ₹2,000 each"
          />
        </Field>
        <Field id="read-by" label="Read by">
          <Select
            id="read-by"
            value={provider ?? ""}
            onChange={(event) => onProvider(event.target.value as ModelProvider)}
            disabled={!models?.length}
            aria-describedby={note ? "read-by-note" : undefined}
          >
            {!models?.length && <option value="">{models ? "The default model" : "Loading the models"}</option>}
            {models?.map((option) => (
              <option key={option.provider} value={option.provider}>{modelLabel(option)}</option>
            ))}
          </Select>
        </Field>
        <Field id="buying-as" label="Buying as">
          <Select id="buying-as" value={keyId} onChange={(event) => onKeyId(event.target.value)}>
            <option value="">You (no agent key)</option>
            {agentKeys.filter((key) => key.is_active).map((key) => (
              <option key={key.id} value={key.id}>{key.name}</option>
            ))}
          </Select>
        </Field>
        <Button type="submit" look="primary" className="max-sm:w-full" disabled={!canAsk || !text.trim()}>
          Ask the agent
        </Button>
        {/* Below the button, so that nothing above it moves when a model needs setting up */}
        {note && (
          <p id="read-by-note" role="status" className="text-sm text-amber max-w-[75ch]">
            {note} Until then, keyword matching reads your requests.
          </p>
        )}
      </form>
    </Panel>
  );
}
