"use client";

import { useState } from "react";
import { api } from "../lib/api";
import { rupees } from "../lib/rules";
import type { CheckoutResponse } from "../types";
import { Dialog } from "./Dialog";
import { Button, Notice } from "./ui";

declare global {
  interface Window {
    Razorpay?: any;
  }
}

interface PaymentDialogProps {
  checkout: CheckoutResponse;
  quantity: number;
  /** The payment ended, well or badly. */
  onFinished: () => void;
  onClose: () => void;
}

export function PaymentDialog({ checkout, quantity, onFinished, onClose }: PaymentDialogProps) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  // Razorpay's own window would end up under this dialog, so this one steps aside while it is open
  const [isAside, setIsAside] = useState(false);

  const finish = async (work: Promise<unknown>, failed: string) => {
    setBusy(true);
    setError(null);
    try {
      await work;
      onFinished();
    } catch (err) {
      setBusy(false);
      setError(err instanceof Error && err.message ? err.message : failed);
    }
  };

  const simulate = (outcome: "success" | "failure") =>
    finish(api.simulatePayment(checkout.proposal_id, outcome), "The simulated payment could not be recorded.");

  const openRazorpay = () => {
    setError(null);
    if (!window.Razorpay) {
      setError("Razorpay's checkout is still loading. Try again in a few seconds.");
      return;
    }
    try {
      new window.Razorpay({
        key: checkout.key_id,
        amount: checkout.amount_paise,
        currency: checkout.currency,
        name: "AgentWallet",
        description: checkout.item_name,
        order_id: checkout.order_id,
        notes: checkout.notes,
        handler: (response: { razorpay_payment_id: string; razorpay_order_id: string; razorpay_signature: string }) => {
          setIsAside(false);
          finish(
            api.verifyPayment(
              checkout.proposal_id,
              response.razorpay_payment_id,
              response.razorpay_order_id,
              response.razorpay_signature
            ),
            "The payment could not be confirmed."
          );
        },
        modal: { ondismiss: () => setIsAside(false) },
        theme: { color: "#2563EB" },
      }).open();
      setIsAside(true);
    } catch {
      setError("Razorpay's checkout could not open. Check that pop-ups are allowed.");
    }
  };

  if (isAside) return null;

  return (
    <Dialog
      title={checkout.simulated ? "Simulated payment" : "Razorpay test payment"}
      onClose={onClose}
      actions={
        checkout.simulated ? (
          <>
            <Button look="primary" className="w-full" onClick={() => simulate("success")} busy={busy && "Recording"}>
              Simulate a successful payment
            </Button>
            <Button className="w-full" onClick={() => simulate("failure")} disabled={busy}>
              Simulate a failed payment
            </Button>
          </>
        ) : (
          <Button look="primary" className="w-full" onClick={openRazorpay} busy={busy && "Checking the signature"}>
            Open Razorpay checkout
          </Button>
        )
      }
    >
      <p className="text-3xl font-bold tracking-display">{rupees(checkout.amount_paise)}</p>
      <p className="mt-1 text-lg">{quantity > 1 && `${quantity} × `}{checkout.item_name}</p>
      <Notice className="mt-5">
        <strong className="font-semibold">No real money moves.</strong>{" "}
        {checkout.simulated
          ? "The server has no Razorpay keys, so nothing is sent to Razorpay. A simulated payment takes the same path through the budget and the audit log as a real one."
          : "Razorpay's checkout opens in test mode. Use one of its test cards or UPI ids."}
      </Notice>
      <dl className="mt-5 grid grid-cols-[auto_1fr] gap-x-6 gap-y-1.5 text-sm">
        <dt className="text-mute">Order</dt>
        <dd className="font-mono break-all">{checkout.order_id}</dd>
        <dt className="text-mute">Receipt</dt>
        <dd className="font-mono break-all">{checkout.receipt}</dd>
      </dl>
      {error && <Notice tone="bad" className="mt-5">{error}</Notice>}
    </Dialog>
  );
}
