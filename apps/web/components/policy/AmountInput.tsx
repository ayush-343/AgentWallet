import { parseRupees, rupeeField } from "../../lib/policyPreview";
import { Input } from "../ui";

interface AmountInputProps {
  id: string;
  value: string;
  onChange: (value: string) => void;
  isInvalid?: boolean;
  /** Id of the help or the error that belongs to it. */
  describedBy?: string;
  /** Only where no visible label points to it. */
  label?: string;
}

/** An amount in rupees. Takes 2000, 2,000 and 2,000.50, and tidies it when the field is left. */
export function AmountInput({ id, value, onChange, isInvalid, describedBy, label }: AmountInputProps) {
  const tidy = () => {
    const paise = parseRupees(value);
    if (paise !== null) onChange(rupeeField(paise));
  };
  return (
    <span className="relative block min-w-0">
      <span aria-hidden="true" className="absolute left-3 inset-y-0 grid place-items-center text-mute pointer-events-none">₹</span>
      <Input
        id={id}
        value={value}
        inputMode="decimal"
        autoComplete="off"
        aria-label={label}
        aria-invalid={isInvalid}
        aria-describedby={describedBy}
        onChange={(event) => onChange(event.target.value)}
        onBlur={tidy}
        className="!pl-7 !pr-2"
      />
    </span>
  );
}
