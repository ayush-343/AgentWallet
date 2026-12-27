"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import { categoryName, KEY_CATEGORIES, parseLimit } from "../../lib/keys";
import type { CreateAgentKeyInput } from "../../lib/api";
import type { AgentApiKey } from "../../types";
import { Dialog } from "../Dialog";
import { Button, Field, Input, Notice } from "../ui";

interface CreateKeyDialogProps {
  onCreateKey: (payload: CreateAgentKeyInput) => Promise<AgentApiKey>;
  onCreated: (key: AgentApiKey) => void;
  onClose: () => void;
}

interface Errors {
  name?: string;
  categories?: string;
  limit?: string;
}

export function CreateKeyDialog({ onCreateKey, onCreated, onClose }: CreateKeyDialogProps) {
  const [name, setName] = useState("");
  const [categories, setCategories] = useState<string[]>([]);
  const [limit, setLimit] = useState("");
  const [errors, setErrors] = useState<Errors>({});
  const [isCreating, setIsCreating] = useState(false);
  const [failure, setFailure] = useState<string | null>(null);
  const formRef = useRef<HTMLFormElement>(null);

  const focusOn = (id: string) => formRef.current?.querySelector<HTMLElement>(`#${id}`)?.focus();

  // The dialog has just opened, with the focus on its Close button.
  useEffect(() => {
    focusOn("key-name");
  }, []);

  const toggle = (code: string) => {
    setCategories(categories.includes(code) ? categories.filter((other) => other !== code) : [...categories, code]);
    setErrors({ ...errors, categories: undefined });
  };

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    const parsed = parseLimit(limit);
    const found: Errors = {
      name: name.trim().length < 2 ? "Enter a name of at least 2 characters." : undefined,
      categories: categories.length === 0 ? "Choose at least one category." : undefined,
      limit: "error" in parsed ? parsed.error : undefined,
    };
    setErrors(found);
    if (found.name) return focusOn("key-name");
    if (found.categories) return focusOn(`category-${KEY_CATEGORIES[0]}`);
    if ("error" in parsed) return focusOn("key-limit");

    setIsCreating(true);
    setFailure(null);
    try {
      onCreated(
        await onCreateKey({
          name: name.trim(),
          allowed_categories: categories,
          max_tx_amount_paise: parsed.paise,
        })
      );
    } catch (err) {
      setFailure(err instanceof Error ? err.message : "Try again.");
      setIsCreating(false);
    }
  };

  return (
    <Dialog
      title="Create a key"
      width="max-w-xl"
      // A key made while the dialog is closed would never be seen.
      onClose={() => !isCreating && onClose()}
      actions={
        <>
          {failure && (
            <Notice tone="bad" className="w-full">
              The key was not created. {failure}
            </Notice>
          )}
          <Button look="primary" type="submit" form="create-key" busy={isCreating && "Creating the key"}>Create the key</Button>
          <Button onClick={onClose} disabled={isCreating}>Cancel</Button>
        </>
      }
    >
      <form id="create-key" ref={formRef} onSubmit={submit} noValidate className="space-y-5">
        <Field id="key-name" label="Name" help="The agent that will use this key, such as Office supplies bot." error={errors.name}>
          <Input
            id="key-name"
            value={name}
            maxLength={255}
            autoComplete="off"
            aria-required="true"
            aria-invalid={Boolean(errors.name)}
            aria-describedby="key-name-help"
            onChange={(event) => {
              setName(event.target.value);
              setErrors({ ...errors, name: undefined });
            }}
          />
        </Field>

        <fieldset aria-describedby="categories-help" className="min-w-0">
          <legend className="mb-1.5 font-medium">What it may buy</legend>
          <div className="grid sm:grid-cols-2 gap-x-6">
            {KEY_CATEGORIES.map((code) => (
              <label key={code} className="flex items-center gap-3 min-h-11 sm:min-h-10 cursor-pointer text-body">
                <input
                  type="checkbox"
                  id={`category-${code}`}
                  checked={categories.includes(code)}
                  onChange={() => toggle(code)}
                  className="size-[18px] shrink-0 accent-blue"
                />
                {categoryName(code)}
              </label>
            ))}
          </div>
          {errors.categories ? (
            <p id="categories-help" role="alert" className="mt-1.5 text-sm text-red">{errors.categories}</p>
          ) : (
            <p id="categories-help" className="mt-1.5 text-sm text-mute">Your policy must allow a category too.</p>
          )}
        </fieldset>

        <Field
          id="key-limit"
          label="Limit per purchase, in rupees (optional)"
          help="Leave it empty for no limit of its own. The limits in your policy always apply."
          error={errors.limit}
        >
          <Input
            id="key-limit"
            value={limit}
            inputMode="decimal"
            autoComplete="off"
            aria-invalid={Boolean(errors.limit)}
            aria-describedby="key-limit-help"
            onChange={(event) => {
              setLimit(event.target.value);
              setErrors({ ...errors, limit: undefined });
            }}
            className="sm:max-w-[220px]"
          />
        </Field>
      </form>
    </Dialog>
  );
}
