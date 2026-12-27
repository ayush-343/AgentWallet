import { effectiveLimits, renewal, splitBudget } from "../../lib/budget";
import { rupees } from "../../lib/rules";
import type { CategoryEnvelope, Policy } from "../../types";
import { Badge, Empty, Panel, TD, TH } from "../ui";
import { BudgetBar } from "./BudgetBar";

const LINK =
  "inline-flex items-center min-h-10 font-semibold text-blue hover:text-blue-dark hover:underline underline-offset-4";

function EnvelopeRow({ envelope, policy }: { envelope: CategoryEnvelope; policy: Policy }) {
  const split = splitBudget(envelope.allocated_paise, envelope.spent_paise ?? 0, envelope.reserved_paise ?? 0);
  const { perPurchase, automatic } = effectiveLimits(envelope, policy);
  const renews = renewal(envelope.recurring_period);

  return (
    <tr>
      <th scope="row" className={`${TD} text-left font-medium !text-ink break-words`}>
        {envelope.name}
        {!envelope.is_active && <span className="ml-2"><Badge>Off</Badge></span>}
        {/* On a narrow screen the row carries what the hidden columns would */}
        <div className="xl:hidden mt-2.5 space-y-1.5 text-sm font-normal text-mute">
          <BudgetBar split={split} size="sm" />
          <p className="md:hidden">{rupees(split.paid)} paid, {rupees(split.held)} held</p>
          <p>Up to {rupees(perPurchase)} per purchase, automatic up to {rupees(automatic)}</p>
          <p>Renews: {renews}</p>
        </div>
      </th>
      <td className={`${TD} hidden xl:table-cell`}>
        <div className="pt-[7px] min-w-28"><BudgetBar split={split} size="sm" /></div>
      </td>
      <td className={`${TD} hidden md:table-cell text-right`}>{rupees(split.paid)}</td>
      <td className={`${TD} hidden md:table-cell text-right`}>{rupees(split.held)}</td>
      <td className={`${TD} text-right !pr-0 xl:!pr-4`}>
        <span className="font-semibold text-ink">{rupees(split.left)}</span>
        <span className="block text-sm text-mute whitespace-nowrap">of {rupees(split.limit)}</span>
        {split.over > 0 && <span className="block text-sm font-medium text-amber whitespace-nowrap">{rupees(split.over)} over</span>}
      </td>
      <td className={`${TD} hidden xl:table-cell text-right`}>{rupees(perPurchase)}</td>
      <td className={`${TD} hidden xl:table-cell text-right`}>{rupees(automatic)}</td>
      <td className={`${TD} hidden xl:table-cell !pr-0 pl-4`}>{renews}</td>
    </tr>
  );
}

export function Envelopes({ envelopes, policy }: { envelopes: CategoryEnvelope[]; policy: Policy }) {
  return (
    <Panel aria-labelledby="envelopes" className="px-5 sm:px-6 pt-5 pb-2">
      <div className="flex items-center justify-between gap-6">
        <h2 id="envelopes" className="text-lg font-semibold tracking-heading">Envelopes</h2>
        <a href="#policy" className={`${LINK} -my-2 shrink-0`}>Change in the policy</a>
      </div>
      <p className="mt-1 mb-2 text-mute max-w-[75ch]">
        An envelope is the budget for one kind of purchase. Its limits and the policy&apos;s both apply, so the lower one is shown.
      </p>
      {envelopes.length === 0 ? (
        <Empty title="This policy has no envelopes">
          Purchases are checked against the policy&apos;s total, daily and per-purchase limits only.
        </Empty>
      ) : (
        <table className="w-full border-collapse">
          <thead>
            <tr>
              <th scope="col" className={TH}>Name</th>
              <th scope="col" className={`${TH} hidden xl:table-cell w-[16%]`}>Used</th>
              <th scope="col" className={`${TH} hidden md:table-cell !text-right`}>Paid</th>
              <th scope="col" className={`${TH} hidden md:table-cell !text-right`}>Held</th>
              <th scope="col" className={`${TH} !text-right !pr-0 xl:!pr-4`}>Left</th>
              <th scope="col" className={`${TH} hidden xl:table-cell !text-right`}>Per purchase</th>
              <th scope="col" className={`${TH} hidden xl:table-cell !text-right`}>Automatic up to</th>
              <th scope="col" className={`${TH} hidden xl:table-cell !pr-0 pl-4`}>Renews</th>
            </tr>
          </thead>
          <tbody>
            {envelopes.map((envelope) => (
              <EnvelopeRow key={envelope.category_code} envelope={envelope} policy={policy} />
            ))}
          </tbody>
        </table>
      )}
    </Panel>
  );
}
