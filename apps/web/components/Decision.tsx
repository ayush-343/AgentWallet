"use client";

import { useState, type ReactNode } from "react";
import { api } from "../lib/api";
import { rupees } from "../lib/rules";
import type { Tone } from "../lib/states";
import { ownNote, verdict, whyChosen } from "../lib/verdict";
import type { BudgetState, CheckoutResponse, ProposalDetail } from "../types";
import { Icon, type IconName } from "./icons";
import { PaymentDialog } from "./PaymentDialog";
import { RulesTable } from "./RulesTable";
import { Button, Field, Input, Notice, Panel } from "./ui";

const BANDS: Record<Tone, [icon: IconName, band: string, iconColor: string]> = {
  neutral: ["clock", "bg-hover border-line", "text-mute"],
  active: ["clock", "bg-blue-tint border-blue-line", "text-blue"],
  good: ["passed", "bg-green-tint border-green-line", "text-green"],
  waiting: ["alert", "bg-amber-tint border-amber-line", "text-amber-icon"],
  bad: ["denied", "bg-red-tint border-red-line", "text-red"],
};

/** States with money set aside, or a failed payment that can be tried again. */
const PAY_LABELS: Partial<Record<ProposalDetail["state"], string>> = {
  APPROVED: "Pay",
  CHECKOUT_CREATED: "Continue payment",
  PAYMENT_FAILED: "Try the payment again",
};

interface DecisionProps {
  proposal: ProposalDetail;
  budget: BudgetState | null;
  /** Called with the new state after an approval, a rejection or a payment. */
  onChanged: (proposal: ProposalDetail) => void;
  /** What else the owner could do, such as taking another item. */
  offer?: ReactNode;
}

/** What the wallet decided about one purchase, why, and what the owner can do now. Give it key={proposal.id}. */
export function Decision({ proposal, budget, onChanged, offer }: DecisionProps) {
  const [note, setNote] = useState("");
  const [hasNote, setHasNote] = useState(false);
  const [busy, setBusy] = useState<"approve" | "reject" | "pay" | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [checkout, setCheckout] = useState<CheckoutResponse | null>(null);

  const { title, tone, reasons } = verdict(proposal);
  const [icon, band, iconColor] = BANDS[tone];
  const [reasonLabel, chosenBecause] = whyChosen(proposal.agent_rationale);
  const writtenNote = ownNote(proposal.approval?.reason);
  const amount = rupees(proposal.amount_paise);
  const isWaiting = proposal.state === "PENDING_APPROVAL";
  const payLabel = PAY_LABELS[proposal.state];
  const leftAfter = budget && budget.available_budget_paise - proposal.amount_paise;

  const act = async (kind: "approve" | "reject" | "pay", work: () => Promise<unknown>, failed: string) => {
    setBusy(kind);
    setError(null);
    try {
      await work();
    } catch (err) {
      setError(err instanceof Error && err.message ? err.message : failed);
    } finally {
      setBusy(null);
    }
  };
  const reload = async () => onChanged(await api.getProposal(proposal.id));

  const approve = () =>
    act("approve", async () => {
      await api.approveProposal(proposal.id, note.trim());
      await reload();
    }, "The approval was not saved. Try again.");
  const reject = () =>
    act("reject", async () => {
      await api.rejectProposal(proposal.id, note.trim());
      await reload();
    }, "The rejection was not saved. Try again.");
  const pay = () =>
    act("pay", async () => setCheckout(await api.createCheckout(proposal.id)), "The payment could not be started. Try again.");

  return (
    <Panel aria-labelledby="decision" className="overflow-clip">
      <header className={`flex gap-3.5 border-b px-5 sm:px-8 py-5 ${band}`}>
        <Icon name={icon} className={`size-8 mt-1 [stroke-width:1.2] ${iconColor}`} />
        <div className="min-w-0" aria-live="polite">
          <h2 id="decision" className="text-2xl sm:text-3xl font-bold tracking-display">{title}</h2>
          {reasons.map((reason) => (
            <p key={reason} className="mt-1.5 text-body max-w-[65ch]">{reason}</p>
          ))}
        </div>
      </header>

      <div className="flex flex-wrap items-center justify-between gap-x-6 gap-y-3 px-5 sm:px-8 pt-6">
        <div className="min-w-0 flex-1 basis-60">
          <h3 className="text-xl font-semibold tracking-heading">
            {proposal.quantity > 1 && `${proposal.quantity} × `}
            {proposal.item_snapshot.name}
          </h3>
          <p className="mt-0.5 text-mute">from {proposal.item_snapshot.merchant_name}</p>
        </div>
        <p className="text-4xl font-bold tracking-display">{amount}</p>
      </div>
      <p className="px-5 sm:px-8 pt-2 pb-4 text-body max-w-[75ch]">
        <span className="font-medium text-ink">{reasonLabel}: </span>
        {chosenBecause}
      </p>

      <div className="px-5 sm:px-8 pb-5">
        <RulesTable rules={proposal.evaluation?.rule_trace ?? []} isWaiting={isWaiting} />
      </div>

      {(isWaiting || payLabel || proposal.approval || error || offer) && (
        <footer className="lg:sticky bottom-0 bg-white border-t border-line px-5 sm:px-8 py-4 space-y-3">
          {proposal.approval && (
            <p className="text-mute">
              {proposal.approval.decision === "APPROVED" ? "Approved" : "Rejected"} by you on{" "}
              {new Date(proposal.approval.decided_at).toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" })}
              {writtenNote ? `. Note: ${writtenNote}` : "."}
            </p>
          )}
          {error && <Notice tone="bad">{error}</Notice>}
          {isWaiting && (
            <>
              <div className="flex flex-wrap items-center justify-between gap-x-6 gap-y-1">
                {leftAfter != null && budget && (
                  <p>
                    {leftAfter >= 0 ? (
                      <>
                        If you approve, the budget goes from {rupees(budget.available_budget_paise)} left to{" "}
                        <strong className="font-semibold">{rupees(leftAfter)}</strong>.
                      </>
                    ) : (
                      <>The budget has {rupees(budget.available_budget_paise)} left, which does not cover this purchase.</>
                    )}
                  </p>
                )}
                {!hasNote && (
                  <Button look="quiet" size="sm" className="-mx-3" onClick={() => setHasNote(true)}>Add a note</Button>
                )}
              </div>
              {hasNote && (
                <Field id="decision-note" label="Note for the audit log">
                  <Input id="decision-note" autoFocus value={note} onChange={(event) => setNote(event.target.value)} />
                </Field>
              )}
              <div className="flex flex-wrap gap-3">
                <Button look="primary" size="lg" className="flex-1" onClick={approve} busy={busy === "approve" && "Approving"} disabled={busy !== null}>
                  Approve {amount}
                </Button>
                <Button look="danger" size="lg" className="px-10" onClick={reject} busy={busy === "reject" && "Rejecting"} disabled={busy !== null}>
                  Reject
                </Button>
              </div>
            </>
          )}
          {offer}
          {payLabel && (
            <Button look="primary" size="lg" className="w-full" onClick={pay} busy={busy === "pay" && "Opening the payment"}>
              {payLabel === "Pay" ? `Pay ${amount}` : payLabel}
            </Button>
          )}
        </footer>
      )}

      {checkout && (
        <PaymentDialog
          checkout={checkout}
          quantity={proposal.quantity}
          onFinished={() => {
            setCheckout(null);
            reload().catch(() => setError("The payment was recorded, but this page could not be updated. Refresh it."));
          }}
          onClose={() => setCheckout(null)}
        />
      )}
    </Panel>
  );
}
