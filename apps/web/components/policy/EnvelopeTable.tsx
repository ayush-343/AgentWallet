"use client";

import { useState } from "react";
import { categoryName } from "../../lib/keys";
import { newEnvelope, type DraftErrors, type EnvelopeDraft } from "../../lib/policyPreview";
import { Icon } from "../icons";
import { Badge, Button, Input, Select, TH } from "../ui";
import { AmountInput } from "./AmountInput";

const AMOUNTS = [
  ["budget", "Budget"],
  ["perPurchase", "Per purchase"],
  ["automatic", "Automatic up to"],
] as const;

const FIELDS = [["category", "Category"], ["name", "Name"], ...AMOUNTS] as const;

interface RowProps {
  envelope: EnvelopeDraft;
  index: number;
  errors: DraftErrors;
  /** Missing when it can't be removed. */
  onRemove?: () => void;
  onChange: (changes: Partial<EnvelopeDraft>) => void;
}

/** One line of the table. On a phone the amounts move under the name, each with its own label. */
function EnvelopeRow({ envelope, index, errors, onRemove, onChange }: RowProps) {
  const id = (field: string) => `envelope-${index}-${field}`;
  const error = (field: string) => errors[`envelopes.${index}.${field}`];
  const problems = FIELDS.filter(([field]) => error(field));
  const category = categoryName(envelope.category);

  return (
    <>
      <tr className="border-t border-line grid grid-cols-3 gap-x-2 gap-y-3 py-4 sm:table-row">
        <td className="col-span-3 flex gap-2 p-0 sm:table-cell sm:py-3 sm:pr-2 align-top">
          <div className="flex-1 min-w-0">
            <Input
              id={id("name")}
              value={envelope.name}
              title={envelope.name}
              maxLength={255}
              autoComplete="off"
              aria-label={`Name of the envelope for ${category}`}
              aria-invalid={Boolean(error("name"))}
              aria-describedby={error("name") ? `${id("name")}-error` : undefined}
              onChange={(event) => onChange({ name: event.target.value })}
            />
            <p className="mt-1.5 text-sm text-mute break-words">
              {category}. {envelope.period === "NONE" ? "Never renews" : `Renews ${envelope.period.toLowerCase()}`}.
              {!envelope.isActive && <span className="ml-2"><Badge>Off</Badge></span>}
            </p>
          </div>
          <span className="sm:hidden"><RemoveButton name={envelope.name} onRemove={onRemove} /></span>
        </td>
        {AMOUNTS.map(([field, label]) => (
          <td key={field} className="p-0 self-end sm:py-3 sm:pr-2 align-top">
            <span aria-hidden="true" className="sm:hidden block mb-1.5 text-sm font-medium text-mute">{label}</span>
            <AmountInput
              id={id(field)}
              value={envelope[field]}
              label={`${label}, ${envelope.name || category}`}
              isInvalid={Boolean(error(field))}
              describedBy={error(field) ? `${id(field)}-error` : undefined}
              onChange={(value) => onChange({ [field]: value })}
            />
          </td>
        ))}
        <td className="hidden sm:table-cell py-3 align-top">
          <RemoveButton name={envelope.name} onRemove={onRemove} />
        </td>
      </tr>
      {problems.length > 0 && (
        <tr className="block sm:table-row">
          <td colSpan={5} className="block sm:table-cell p-0 pb-4 text-sm text-red">
            {problems.map(([field, label]) => (
              <p key={field} id={`${id(field)}-error`} role="alert">{label}: {error(field)}</p>
            ))}
          </td>
        </tr>
      )}
    </>
  );
}

function RemoveButton({ name, onRemove }: { name: string; onRemove?: () => void }) {
  return (
    <button
      type="button"
      onClick={onRemove}
      disabled={!onRemove}
      aria-label={`Remove the envelope ${name}`}
      title={onRemove ? undefined : "One envelope has to stay"}
      className="grid place-items-center size-11 rounded text-mute hover:bg-red-tint hover:text-red transition-colors disabled:opacity-40 disabled:hover:bg-transparent disabled:hover:text-mute"
    >
      <Icon name="trash" />
    </button>
  );
}

interface EnvelopeTableProps {
  envelopes: EnvelopeDraft[];
  errors: DraftErrors;
  /** Categories that can get an envelope. */
  choices: string[];
  /** The last envelope has to stay. */
  keepOne?: boolean;
  onChange: (envelopes: EnvelopeDraft[]) => void;
}

export function EnvelopeTable({ envelopes, errors, choices, keepOne = false, onChange }: EnvelopeTableProps) {
  const free = choices.filter((code) => !envelopes.some((envelope) => envelope.category === code));
  const [picked, setPicked] = useState("");
  const chosen = free.includes(picked) ? picked : free[0];

  return (
    <div>
      {envelopes.length === 0 ? (
        <p className="border-y border-line py-5 text-mute">
          No envelopes. Purchases are checked against the limits of the policy only.
        </p>
      ) : (
        <table className="w-full border-collapse block sm:table border-b border-line">
          <thead className="hidden sm:table-header-group">
            <tr>
              <th scope="col" className={TH}>Name</th>
              {AMOUNTS.map(([field, label]) => (
                <th key={field} scope="col" className={`${TH} w-[108px] !pr-0`}>{label}</th>
              ))}
              <th scope="col" className="w-11"><span className="sr-only">Remove</span></th>
            </tr>
          </thead>
          <tbody className="block sm:table-row-group">
            {envelopes.map((envelope, index) => (
              <EnvelopeRow
                key={`${envelope.category}-${index}`}
                envelope={envelope}
                index={index}
                errors={errors}
                onChange={(changes) => onChange(envelopes.map((each, at) => (at === index ? { ...each, ...changes } : each)))}
                onRemove={
                  keepOne && envelopes.length === 1
                    ? undefined
                    : () => {
                        onChange(envelopes.filter((_, at) => at !== index));
                        requestAnimationFrame(() => document.getElementById("new-envelope")?.focus({ preventScroll: true }));
                      }
                }
              />
            ))}
          </tbody>
        </table>
      )}
      <div className="mt-5">
        <label htmlFor="new-envelope" className="block mb-1.5 font-medium text-ink">Another envelope</label>
        <div className="flex gap-3">
          <Select
            id="new-envelope"
            value={chosen ?? ""}
            disabled={!chosen}
            onChange={(event) => setPicked(event.target.value)}
            className="flex-1 sm:flex-none sm:w-80"
          >
            {chosen ? (
              free.map((code) => <option key={code} value={code}>{categoryName(code)}</option>)
            ) : (
              <option value="">Every category has one</option>
            )}
          </Select>
          <Button icon="plus" disabled={!chosen} onClick={() => onChange([...envelopes, newEnvelope(chosen)])}>Add</Button>
        </div>
      </div>
    </div>
  );
}
