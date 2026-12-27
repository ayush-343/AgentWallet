"use client";

import { useState } from "react";
import { categoryName } from "../../lib/keys";
import { categoryCode, type DraftErrors, type PolicyDraft } from "../../lib/policyPreview";
import { Notice, TH } from "../ui";
import { AddEntry } from "./AddEntry";

interface CategoryRulesProps {
  draft: PolicyDraft;
  errors: DraftErrors;
  choices: string[];
  onChange: (changes: Partial<PolicyDraft>) => void;
}

const LISTS = [
  ["allowed", "Allowed", "Allow"],
  ["blocked", "Blocked", "Block"],
] as const;

export function CategoryRules({ draft, errors, choices, onChange }: CategoryRulesProps) {
  const [added, setAdded] = useState<string[]>([]);
  const codes = [...choices, ...added];

  const toggle = (list: "allowed" | "blocked", code: string) => {
    const other = list === "allowed" ? "blocked" : "allowed";
    const isOn = draft[list].includes(code);
    onChange({
      [list]: isOn ? draft[list].filter((each) => each !== code) : [...draft[list], code],
      // A category is never both.
      [other]: isOn ? draft[other] : draft[other].filter((each) => each !== code),
    });
  };

  const add = (text: string) => {
    const code = categoryCode(text);
    if (codes.includes(code)) return `${categoryName(code)} is already in the list.`;
    setAdded([...added, code]);
    onChange({ allowed: [...draft.allowed, code] });
    return null;
  };

  return (
    <div className="space-y-5">
      <div>
        <table className="w-full border-collapse">
          <thead>
            <tr>
              <th scope="col" className={TH}>Category</th>
              {LISTS.map(([list, title]) => (
                <th key={list} scope="col" className={`${TH} w-20 sm:w-24 !pr-0 !text-center`}>{title}</th>
              ))}
            </tr>
          </thead>
          <tbody className="border-b border-line">
            {codes.map((code) => (
              <tr key={code} className="border-t border-line">
                <th scope="row" className="py-2 pr-4 text-left font-medium text-ink break-words">{categoryName(code)}</th>
                {LISTS.map(([list, , verb]) => (
                  <td key={list} className="p-0">
                    <label className="grid place-items-center h-10 cursor-pointer hover:bg-hover">
                      <input
                        type="checkbox"
                        checked={draft[list].includes(code)}
                        aria-label={`${verb} ${categoryName(code)}`}
                        aria-invalid={Boolean(errors.categories) && draft.allowed.includes(code) && draft.blocked.includes(code)}
                        onChange={() => toggle(list, code)}
                        className="size-[18px] accent-blue cursor-pointer"
                      />
                    </label>
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
        {errors.categories && <p role="alert" className="mt-1.5 text-sm text-red">{errors.categories}</p>}
      </div>
      {draft.allowed.length === 0 && (
        <Notice tone="waiting">
          No category is allowed by name, so agents can buy anything that is not blocked and fits the policy&apos;s
          purpose: “{draft.purpose}”.
        </Notice>
      )}
      <AddEntry id="add-category" label="Another category" help="It has to match the category in the shop's catalog." onAdd={add} />
    </div>
  );
}
