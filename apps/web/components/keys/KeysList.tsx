import type { ReactNode } from "react";
import { byKeyState, categoryName, keyState, shortDate, whenUsed, type KeyState } from "../../lib/keys";
import { rupees } from "../../lib/rules";
import type { Tone } from "../../lib/states";
import type { AgentApiKey } from "../../types";
import { Badge, Button, TD, TH } from "../ui";

const STATES: Record<KeyState, [label: string, tone: Tone]> = {
  active: ["Active", "good"],
  expired: ["Expired", "neutral"],
  revoked: ["Revoked", "neutral"],
};

function describe(key: AgentApiKey) {
  const state = keyState(key);
  const [label, tone] = STATES[state];
  return {
    isActive: state === "active",
    badge: <Badge tone={tone}>{label}</Badge>,
    // The API reads an empty list as every category that the policy allows.
    categories: key.allowed_categories.map(categoryName).join(", ") || "All in the policy",
    limit: key.max_tx_amount_paise === null ? "No own limit" : rupees(key.max_tx_amount_paise),
    dates: (
      <span className="block mt-0.5 text-sm text-mute">
        Created {shortDate(key.created_at)}
        {key.expires_at && <span className="block">Ends {shortDate(key.expires_at)}</span>}
      </span>
    ),
  };
}

function Fact({ name, children }: { name: string; children: ReactNode }) {
  return (
    <div className="flex justify-between gap-6">
      <dt className="shrink-0 text-mute">{name}</dt>
      <dd className="min-w-0 text-right break-words">{children}</dd>
    </div>
  );
}

interface KeysListProps {
  agentKeys: AgentApiKey[];
  onRevoke: (key: AgentApiKey) => void;
}

/** A table when there is room for one, and a block for each key when there is not. */
export function KeysList({ agentKeys, onRevoke }: KeysListProps) {
  const keys = byKeyState(agentKeys);
  const revokeButton = (key: AgentApiKey, className: string) => (
    <Button look="danger" size="sm" className={className} onClick={() => onRevoke(key)}>
      Revoke<span className="sr-only"> {key.name}</span>
    </Button>
  );

  return (
    <>
      <table className="hidden lg:table w-full border-collapse">
        <thead>
          <tr>
            <th scope="col" className={`${TH} w-[30%]`}>Agent and key</th>
            <th scope="col" className={TH}>May buy</th>
            <th scope="col" className={`${TH} !text-right !pr-6`}>Limit per purchase</th>
            <th scope="col" className={TH}>Last used</th>
            <th scope="col" className={TH}>State</th>
            <th scope="col" className={`${TH} !pr-0`}><span className="sr-only">Action</span></th>
          </tr>
        </thead>
        <tbody>
          {keys.map((key) => {
            const { isActive, badge, categories, limit, dates } = describe(key);
            const color = isActive ? "" : "!text-mute";
            return (
              <tr key={key.id}>
                <th scope="row" className={`${TD} text-left font-normal`}>
                  <span className={`block break-words ${isActive ? "font-medium text-ink" : "text-mute"}`}>{key.name}</span>
                  <span className="block mt-0.5 font-mono text-sm text-mute break-all">{key.key_prefix}</span>
                </th>
                <td className={`${TD} ${color}`}>{categories}</td>
                <td className={`${TD} !pr-6 text-right whitespace-nowrap ${isActive ? "font-medium !text-ink" : color}`}>{limit}</td>
                <td className={`${TD} whitespace-nowrap ${color}`}>
                  {whenUsed(key.last_used_at)}
                  {dates}
                </td>
                <td className={TD}>{badge}</td>
                <td className={`${TD} !pr-0 text-right`}>{isActive && revokeButton(key, "-my-1.5")}</td>
              </tr>
            );
          })}
        </tbody>
      </table>

      <ul className="lg:hidden">
        {keys.map((key) => {
          const { isActive, badge, categories, limit, dates } = describe(key);
          return (
            <li key={key.id} className="py-5 border-t border-line">
              <div className="flex items-start justify-between gap-4">
                <h3 className={`min-w-0 break-words ${isActive ? "font-semibold" : "font-normal text-mute"}`}>{key.name}</h3>
                {badge}
              </div>
              <p className="mt-0.5 font-mono text-sm text-mute break-all">{key.key_prefix}</p>
              <dl className={`mt-3 space-y-1.5 ${isActive ? "text-body" : "text-mute"}`}>
                <Fact name="Limit per purchase">
                  <span className={isActive ? "font-medium text-ink" : ""}>{limit}</span>
                </Fact>
                <Fact name="May buy">{categories}</Fact>
                <Fact name="Last used">{whenUsed(key.last_used_at)}</Fact>
              </dl>
              {dates}
              {isActive && revokeButton(key, "mt-4")}
            </li>
          );
        })}
      </ul>
    </>
  );
}
