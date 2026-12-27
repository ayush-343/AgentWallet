import type { DraftErrors, PolicyDraft } from "../../lib/policyPreview";
import { Field } from "../ui";
import { AmountInput } from "./AmountInput";

const LIMITS = [
  ["total", "In total", "Counts every purchase so far, also under earlier versions. It never resets."],
  ["daily", "Per day", "All purchases of one day together. Anything beyond it is denied."],
  ["perPurchase", "Per purchase", "A larger purchase is denied."],
  ["automatic", "Automatic up to", "A larger purchase needs your approval."],
] as const;

interface LimitFieldsProps {
  draft: PolicyDraft;
  errors: DraftErrors;
  onChange: (changes: Partial<PolicyDraft>) => void;
}

/** The four limits every purchase is checked against. */
export function LimitFields({ draft, errors, onChange }: LimitFieldsProps) {
  return (
    <div className="grid sm:grid-cols-2 gap-x-6 gap-y-5">
      {LIMITS.map(([field, label, help]) => (
        <Field key={field} id={`limit-${field}`} label={label} help={help} error={errors[field]}>
          <AmountInput
            id={`limit-${field}`}
            value={draft[field]}
            isInvalid={Boolean(errors[field])}
            describedBy={`limit-${field}-help`}
            onChange={(value) => onChange({ [field]: value })}
          />
        </Field>
      ))}
    </div>
  );
}
