import { barWidths, describeSplit, type BudgetSplit } from "../../lib/budget";

/** Paid, held and left use the same colour everywhere on this screen. */
export const PART_COLORS = { paid: "bg-ink", held: "bg-amber-icon", left: "bg-line" };

const SIZES = { sm: { height: "h-2", minPercent: 4 }, lg: { height: "h-4", minPercent: 1 } };

/** One bar for the whole amount. Put the amounts next to it: the colours only repeat them. */
export function BudgetBar({ split, size }: { split: BudgetSplit; size: keyof typeof SIZES }) {
  const { height, minPercent } = SIZES[size];
  const widths = barWidths(split, minPercent);

  return (
    <div role="img" aria-label={describeSplit(split)} className={`flex w-full overflow-hidden rounded-sm bg-hover ${height}`}>
      {(["paid", "held", "left"] as const).map(
        (part) => widths[part] > 0 && <span key={part} className={PART_COLORS[part]} style={{ width: `${widths[part]}%` }} />
      )}
    </div>
  );
}
