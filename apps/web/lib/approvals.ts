import type { ProposalDetail } from "../types";

/** Purchases that wait for the owner, oldest first. */
export const waitingPurchases = (proposals: ProposalDetail[]) =>
  proposals
    .filter(({ state }) => state === "PENDING_APPROVAL")
    .sort((a, b) => Date.parse(a.created_at) - Date.parse(b.created_at));

/** Purchases that the owner approved or rejected, last decision first. */
export const decidedByOwner = (proposals: ProposalDetail[]) =>
  proposals
    .filter(({ approval }) => approval)
    .sort((a, b) => Date.parse(b.approval!.decided_at) - Date.parse(a.approval!.decided_at));

/** The list with one purchase replaced by what the API just said about it, unless the list is newer. */
export function withUpdate(proposals: ProposalDetail[], updated: ProposalDetail | null): ProposalDetail[] {
  if (!updated) return proposals;
  return proposals.map((proposal) =>
    proposal.id === updated.id && Date.parse(updated.updated_at) >= Date.parse(proposal.updated_at) ? updated : proposal
  );
}

const plural = (count: number, unit: string) => `${count} ${unit}${count === 1 ? "" : "s"}`;

export function waitingFor(since: string, now: number): string {
  const minutes = Math.floor((now - Date.parse(since)) / 60_000);
  if (minutes < 1) return "less than a minute";
  if (minutes < 60) return plural(minutes, "minute");
  if (minutes < 60 * 24) return plural(Math.floor(minutes / 60), "hour");
  return plural(Math.floor(minutes / (60 * 24)), "day");
}
