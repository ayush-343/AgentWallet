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
  onSuccess: () => void;
  onClose: () => void;
}

export function RazorpayModal({
  checkoutData,
  onSuccess,
  onClose,
}: RazorpayModalProps) {
  const [isVerifying, setIsVerifying] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  if (!checkoutData) return null;

  const handleLaunchRazorpay = () => {
    setErrorMsg(null);
    if (typeof window !== "undefined" && window.Razorpay) {
      try {
        const options = {
          key: checkoutData.key_id,
          amount: checkoutData.amount_paise,
          currency: checkoutData.currency,
          name: "AgentWallet Demo Store",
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
              setIsVerifying(false);
              onSuccess();
            } catch (err: any) {
              setIsVerifying(false);
              setErrorMsg(err.message || "Payment verification failed.");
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
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/75 backdrop-blur-md animate-in fade-in duration-200">
      <div className="w-full max-w-md p-6 rounded-2xl bg-[#0A0F1D] border border-cyan-500/30 shadow-2xl space-y-4">
        {/* Header */}
        <div className="flex items-center justify-between pb-3 border-b border-slate-800">
          <div className="flex items-center gap-2.5">
            <div className="w-9 h-9 rounded-xl bg-cyan-500/10 text-cyan-400 border border-cyan-500/20 flex items-center justify-center">
              <span className="material-symbols-outlined text-xl">payments</span>
            </div>
            <div>
              <h3 className="text-base font-bold text-slate-100">
                Razorpay Test Mode Checkout
              </h3>
              <span className="text-[10px] font-mono text-amber-400">
                Live Test Mode Gateway
              </span>
            </div>
          </div>

          <button
            onClick={onClose}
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
          Click below to open the hosted Razorpay checkout popup. You can use standard test UPI or cards to complete the settlement.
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
          <button
            onClick={handleLaunchRazorpay}
            disabled={isVerifying}
            className="w-full py-3 px-4 rounded-xl text-xs font-mono font-bold text-black bg-gradient-to-r from-emerald-400 to-cyan-400 hover:from-emerald-300 hover:to-cyan-300 shadow-glow-emerald disabled:opacity-50 transition-all flex items-center justify-center gap-2"
          >
            <span
              className={`material-symbols-outlined text-base ${
                isVerifying ? "animate-spin" : ""
              }`}
            >
              {isVerifying ? "sync" : "launch"}
            </span>
            <span>
              {isVerifying
                ? "Verifying Signature & Settling Budget..."
                : "Open Razorpay Test Mode Popup"}
            </span>
          </button>
        </div>
      </div>
    </div>
  );
}
