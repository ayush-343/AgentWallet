import type { PolicyDraft } from "../../lib/policyPreview";
import { Icon } from "../icons";
import { Notice } from "../ui";
import { AddEntry } from "./AddEntry";

interface SellerRulesProps {
  draft: PolicyDraft;
  /** Names by seller id, as far as they are known from purchases. */
  names: Map<string, string>;
  onChange: (changes: Partial<PolicyDraft>) => void;
}

export function SellerRules({ draft, names, onChange }: SellerRulesProps) {
  const add = (text: string) => {
    const id = text.trim();
    if (draft.sellers.some((seller) => seller.toLowerCase() === id.toLowerCase())) return "This seller is already in the list.";
    onChange({ sellers: [...draft.sellers, id] });
    return null;
  };

  return (
    <div className="space-y-5">
      {draft.sellers.length === 0 ? (
        <Notice tone="waiting">No seller is listed, so agents can buy from any seller.</Notice>
      ) : (
        <ul aria-label="Approved sellers" className="border-b border-line">
          {draft.sellers.map((seller) => (
            <li key={seller} className="flex items-center gap-3 border-t border-line">
              <p className="min-w-0 flex-1 py-2.5 break-words">
                <span className="font-medium">{names.get(seller) ?? seller}</span>
                {names.has(seller) && <span className="block text-sm text-mute">{seller}</span>}
              </p>
              <button
                type="button"
                aria-label={`Remove ${names.get(seller) ?? seller}`}
                onClick={() => {
                  onChange({ sellers: draft.sellers.filter((each) => each !== seller) });
                  document.getElementById("add-seller")?.focus({ preventScroll: true });
                }}
                className="grid place-items-center size-10 rounded text-mute hover:bg-red-tint hover:text-red transition-colors"
              >
                <Icon name="trash" />
              </button>
            </li>
          ))}
        </ul>
      )}
      <AddEntry id="add-seller" label="Another seller" help="The seller's id in the shop's catalog, such as aws-cloud-india." onAdd={add} />
      <label className="flex items-start gap-3 py-1 cursor-pointer">
        <input
          type="checkbox"
          checked={draft.newSellersNeedApproval}
          onChange={(event) => onChange({ newSellersNeedApproval: event.target.checked })}
          aria-describedby="new-sellers-help"
          className="mt-0.5 size-[18px] shrink-0 accent-blue"
        />
        <span>
          <span className="block font-medium">New sellers need your approval</span>
          <span id="new-sellers-help" className="block mt-0.5 text-sm text-mute max-w-[65ch]">
            A seller is new until you have paid it once. This only matters while the list above is empty, because
            otherwise every seller outside it is denied.
          </span>
        </span>
      </label>
    </div>
  );
}
