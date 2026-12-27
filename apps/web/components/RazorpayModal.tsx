"use client";

import React, { useState } from "react";
import { api } from "../lib/api";
import { CheckoutResponse } from "../types";

declare global {
  interface Window {
    Razorpay?: any;
  }
}

interface RazorpayModalProps {
  checkoutData: CheckoutResponse | null;
  /** The payment ended, well or badly. */
  onFinished: () => void;
  onClose: () => void;
}

export function RazorpayModal({
  checkoutData,
  onFinished,
  onClose,
}: RazorpayModalProps) {
  const [isVerifying, setIsVerifying] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  if (!checkoutData) return null;

  const handleSimulate = async (outcome: "success" | "failure") => {
    setIsVerifying(true);
    setErrorMsg(null);
    try {
      await api.simulatePayment(checkoutData.proposal_id, outcome);
      onFinished();
    } catch (err: any) {
      setIsVerifying(false);
      setErrorMsg(err.message || "The simulated payment could not be recorded.");
    }
  };

  const handleLaunchRazorpay = () => {
    setErrorMsg(null);
    if (typeof window !== "undefined" && window.Razorpay) {
      try {
        const options = {
          key: checkoutData.key_id,
          amount: checkoutData.amount_paise,
          currency: checkoutData.currency,
          name: "AgentWallet",
          description: checkoutData.item_name,
          order_id: checkoutData.order_id,
          notes: checkoutData.notes,
          handler: async (response: {
            razorpay_payment_id: string;
            razorpay_order_id: string;
            razorpay_signature: string;
          }) => {
            setIsVerifying(true);
            try {
              await api.verifyPayment(
                checkoutData.proposal_id,
                response.razorpay_payment_id,
                response.razorpay_order_id,
                response.razorpay_signature
              );
              onFinished();
            } catch (err: any) {
              setIsVerifying(false);
              setErrorMsg(err.message || "The payment could not be confirmed.");
            }
          },
          theme: {
            color: "#4cd7f6",
          },
          modal: {
            ondismiss: () => {
              // dismissed
            },
          },
        };

        const rzp = new window.Razorpay(options);
        rzp.open();
      } catch (err: any) {
        setErrorMsg("Failed to open Razorpay checkout popup. Ensure popups are allowed.");
      }
    } else {
      setErrorMsg("Razorpay SDK is loading. Please try again in a few seconds.");
    }
  };

  return (
    <div className="fixed inset-0 !m-0 z-50 flex items-center justify-center p-4 bg-black/75 backdrop-blur-md animate-in fade-in duration-200">
      <div className="w-full max-w-md p-6 rounded-2xl bg-[#0A0F1D] border border-cyan-500/30 shadow-2xl space-y-4">
        {/* Header */}
        <div className="flex items-center justify-between pb-3 border-b border-slate-800">
          <div className="flex items-center gap-2.5">
            <div className="w-9 h-9 rounded-xl bg-cyan-500/10 text-cyan-400 border border-cyan-500/20 flex items-center justify-center">
              <span className="material-symbols-outlined text-xl">payments</span>
            </div>
            <div>
              <h3 className="text-base font-bold text-slate-100">
                {checkoutData.simulated ? "Simulated payment" : "Razorpay test payment"}
              </h3>
              <span className="text-xs text-amber-300">No real money moves</span>
            </div>
          </div>

          <button
            onClick={onClose}
            aria-label="Close"
            className="p-1 rounded-lg text-slate-400 hover:text-slate-100 hover:bg-slate-800 transition-colors"
          >
            <span className="material-symbols-outlined">close</span>
          </button>
        </div>

        {/* Order Details */}
        <div className="p-4 rounded-xl bg-slate-900/80 border border-slate-800 space-y-2 text-xs">
          <div className="flex justify-between items-baseline">
            <span className="text-slate-400">Item:</span>
            <span className="font-semibold text-slate-100 text-right">
              {checkoutData.item_name}
            </span>
          </div>
          <div className="flex justify-between items-baseline">
            <span className="text-slate-400">Amount:</span>
            <span className="font-mono font-bold text-emerald-400 text-sm">
              ₹{(checkoutData.amount_paise / 100).toLocaleString("en-IN", {
                minimumFractionDigits: 2,
              })}{" "}
              {checkoutData.currency}
            </span>
          </div>
          <div className="flex justify-between items-baseline">
            <span className="text-slate-400">Order ID:</span>
            <span className="font-mono text-cyan-300 text-[11px]">
              {checkoutData.order_id}
            </span>
          </div>
          <div className="flex justify-between items-baseline">
            <span className="text-slate-400">Receipt Ref:</span>
            <span className="font-mono text-slate-400 text-[11px]">
              {checkoutData.receipt}
            </span>
          </div>
        </div>

        <p className="text-xs text-slate-400 leading-relaxed">
          {checkoutData.simulated
            ? "The server has no Razorpay keys, so nothing is sent to Razorpay. A simulated payment takes the same path through the budget and the audit log as a real one."
            : "Razorpay's checkout opens in test mode. Use one of its test cards or UPI ids."}
        </p>

        {errorMsg && (
          <div className="p-3 rounded-xl bg-rose-950/40 border border-rose-500/40 text-xs text-rose-300 flex items-center gap-2">
            <span className="material-symbols-outlined text-base text-rose-400">
              error
            </span>
            <span>{errorMsg}</span>
          </div>
        )}

        <div className="pt-2 flex flex-col gap-2">
          {checkoutData.simulated ? (
            <>
              <button
                onClick={() => handleSimulate("success")}
                disabled={isVerifying}
                className="w-full py-3 px-4 rounded-xl text-sm font-bold text-black bg-emerald-400 hover:bg-emerald-300 disabled:opacity-50 transition-colors"
              >
                {isVerifying ? "Recording..." : "Simulate a successful payment"}
              </button>
              <button
                onClick={() => handleSimulate("failure")}
                disabled={isVerifying}
                className="w-full py-2.5 px-4 rounded-xl text-sm font-semibold text-rose-300 bg-rose-500/10 hover:bg-rose-500/20 border border-rose-500/30 disabled:opacity-50 transition-colors"
              >
                Simulate a failed payment
              </button>
            </>
          ) : (
            <button
              onClick={handleLaunchRazorpay}
              disabled={isVerifying}
              className="w-full py-3 px-4 rounded-xl text-sm font-bold text-black bg-emerald-400 hover:bg-emerald-300 disabled:opacity-50 transition-colors"
            >
              {isVerifying ? "Checking the signature..." : "Open Razorpay checkout"}
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
