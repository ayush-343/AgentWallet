import { splitBudget } from "../../lib/budget";
import { rupees } from "../../lib/rules";
import type { BudgetState } from "../../types";
import { Notice, Panel } from "../ui";
import { BudgetBar, PART_COLORS } from "./BudgetBar";

function Today({ budget }: { budget: BudgetState }) {
  const { daily_spent_paise: spent, daily_limit_paise: limit, daily_remaining_paise: left } = budget;
  return (
    <p>
      <span className="font-medium text-ink">Today: </span>
      {spent > limit
        ? `${rupees(spent)} spent, ${rupees(spent - limit)} over the daily limit of ${rupees(limit)}.`
        : `${rupees(spent)} spent, ${rupees(left)} left of the ${rupees(limit)} daily limit.`}{" "}
      A purchase counts on the day it is approved.
    </p>
  );
}

/** The whole budget as one bar, with the amounts in words and numbers. */
export function TotalBudget({ budget, policyName }: { budget: BudgetState; policyName: string }) {
  const split = splitBudget(budget.total_limit_paise, budget.total_captured_paise, budget.total_reserved_paise);
  const isOver = split.over > 0;

  return (
    <Panel aria-labelledby="total-budget" className="px-5 sm:px-6 py-6">
      <h2 id="total-budget" className="text-2xl font-bold tracking-display">
        {isOver ? `${rupees(split.over)} over` : `${rupees(split.left)} left`}{" "}
        <span className="font-medium text-mute">
          {isOver ? `the ${rupees(split.limit)} budget` : `of ${rupees(split.limit)}`}
        </span>
      </h2>
      <p className="mt-1 text-mute break-words">{policyName}</p>

      <div className="mt-5">
        <BudgetBar split={split} size="lg" />
      </div>
      <dl className="mt-4 flex flex-wrap gap-x-10 gap-y-2">
        {(["paid", "held", "left"] as const).map((part) => (
          <div key={part} className="flex items-center gap-2">
            <span aria-hidden="true" className={`size-3 rounded-sm ${PART_COLORS[part]}`} />
            <dt className="text-mute capitalize">{part}</dt>
            <dd className="font-semibold">{rupees(split[part])}</dd>
          </div>
        ))}
      </dl>

      {isOver && (
        <Notice tone="waiting" className="mt-5">
          Paid and held money is more than this policy allows in total. New purchases are denied until the policy has a
          larger total, or enough held money is released.
        </Notice>
      )}
      <div className="mt-5 border-t border-line pt-4 space-y-1 text-body">
        <p>
          <span className="font-medium text-ink">Held </span>
          is money set aside for approved purchases that are not paid yet.
        </p>
        <Today budget={budget} />
      </div>
    </Panel>
  );
}
