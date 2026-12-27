import { rupees } from "../../lib/rules";
import type { Suggestion } from "../../types";
import { Button } from "../ui";

interface SuggestionOfferProps {
  suggestion: Suggestion;
  onTake: (suggestion: Suggestion) => void;
}

/** An item the policy would allow. Taking it starts a new run for exactly that item. */
export function SuggestionOffer({ suggestion, onTake }: SuggestionOfferProps) {
  return (
    <div className="flex flex-wrap items-center justify-between gap-x-6 gap-y-3">
      <div className="min-w-0 flex-1 basis-52">
        <p className="font-semibold">
          The agent also found {suggestion.quantity > 1 && `${suggestion.quantity} × `}
          {suggestion.item_name}, {rupees(suggestion.amount_paise)}
        </p>
        <p className="mt-0.5 text-mute">
          {suggestion.decision === "APPROVE"
            ? "The policy would approve this one."
            : "The policy allows this one, after you approve it."}
        </p>
      </div>
      <Button look="primary" onClick={() => onTake(suggestion)}>Propose this instead</Button>
    </div>
  );
}
