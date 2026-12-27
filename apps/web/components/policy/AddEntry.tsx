"use client";

import { useState, type ReactNode } from "react";
import { Button, Field, Input } from "../ui";

interface AddEntryProps {
  id: string;
  label: string;
  help: ReactNode;
  /** Adds what was typed, or returns why it can't. */
  onAdd: (text: string) => string | null;
}

/** One field and a button, to add a line to a list inside a larger form. */
export function AddEntry({ id, label, help, onAdd }: AddEntryProps) {
  const [text, setText] = useState("");
  const [error, setError] = useState<string | null>(null);

  const add = () => {
    const problem = text.trim() ? onAdd(text) : "Type something first.";
    setError(problem);
    if (!problem) setText("");
  };

  return (
    <Field id={id} label={label} help={help} error={error}>
      <div className="flex gap-3">
        <Input
          id={id}
          value={text}
          maxLength={64}
          autoComplete="off"
          aria-invalid={Boolean(error)}
          aria-describedby={`${id}-help`}
          onChange={(event) => {
            setText(event.target.value);
            setError(null);
          }}
          onKeyDown={(event) => {
            if (event.key !== "Enter") return;
            // Enter would save the whole policy.
            event.preventDefault();
            add();
          }}
          className="sm:max-w-xs"
        />
        <Button icon="plus" onClick={add}>Add</Button>
      </div>
    </Field>
  );
}
