"use client";

import React, { useEffect, useState } from "react";
import { api } from "../lib/api";
import { AuditEvent, ProposalDetail } from "../types";

interface AuditTrailTabProps {
  proposals: ProposalDetail[];
  onRefresh: () => void;
}

export function AuditTrailTab({ proposals, onRefresh }: AuditTrailTabProps) {
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const selectedProposal = proposals.find((p) => p.id === selectedId) ?? proposals[0] ?? null;
  const proposalId = selectedProposal?.id;
  const [timeline, setTimeline] = useState<AuditEvent[]>([]);
  const [isLoadingAudit, setIsLoadingAudit] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [copiedPayloadId, setCopiedPayloadId] = useState<string | null>(null);

  useEffect(() => {
    if (!proposalId) return;
    // Ignore a slow reply for a proposal the user has already moved away from.
    let isCurrent = true;

    const fetchTimeline = async () => {
      setIsLoadingAudit(true);
      setErrorMsg(null);
      try {
        const events = await api.getProposalAudit(proposalId);
        if (isCurrent) setTimeline(events);
      } catch (err: any) {
        if (isCurrent) setErrorMsg(err.message || "Failed to load audit timeline");
      } finally {
        if (isCurrent) setIsLoadingAudit(false);
      }
    };

    fetchTimeline();
    return () => {
      isCurrent = false;
    };
  }, [proposalId, selectedProposal?.state]);

  const handleCopyPayload = (eventId: string, payload: Record<string, any>) => {
    navigator.clipboard.writeText(JSON.stringify(payload, null, 2));
    setCopiedPayloadId(eventId);
    setTimeout(() => setCopiedPayloadId(null), 2000);
  };

  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
      {/* 1. Proposals List */}
      <div className="lg:col-span-5 space-y-4">
        <div className="p-5 rounded-2xl bg-[#0C2340]/60 border border-slate-800/90 shadow-xl backdrop-blur-md">
          <div className="flex items-center justify-between pb-3 border-b border-slate-800/80">
            <h3 className="text-sm font-bold text-slate-100 flex items-center gap-2">
              <span className="material-symbols-outlined text-cyan-400">
                receipt_long
              </span>
              Procurement Audit Sessions
            </h3>
            <span className="text-xs font-mono text-slate-400">
              {proposals.length} Total
            </span>
          </div>

          {proposals.length === 0 ? (
            <div className="py-12 text-center text-xs text-slate-500">
              No procurement proposals found. Run an agent request first.
            </div>
          ) : (
            <div className="mt-3 space-y-2.5 max-h-[650px] overflow-y-auto pr-1">
              {proposals.map((prop) => {
                const isSelected = selectedProposal?.id === prop.id;
                const itemName = prop.item_snapshot?.name || "Item";
                const amount = (prop.amount_paise / 100).toLocaleString("en-IN", {
                  minimumFractionDigits: 2,
                });

                return (
                  <button
                    key={prop.id}
                    onClick={() => setSelectedId(prop.id)}
                    className={`w-full text-left rounded-xl border p-3.5 transition-all ${
                      isSelected
                        ? "border-cyan-500/60 bg-slate-900 shadow-glow"
                        : "border-slate-800 bg-slate-900/40 hover:border-slate-700 hover:bg-slate-900/70"
                    }`}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <p className="text-xs font-bold text-slate-100 line-clamp-1">
                        {itemName}
                      </p>
                      <span className="text-xs font-mono font-bold text-cyan-300 shrink-0">
                        ₹{amount}
                      </span>
                    </div>

                    <div className="mt-2 flex items-center justify-between text-[11px]">
                      <span
                        className={`inline-flex items-center gap-1 rounded-full px-2 py-0.2 text-[10px] font-mono font-semibold ${
                          prop.state === "PAID" || prop.state === "APPROVED"
                            ? "bg-emerald-500/15 text-emerald-300 border border-emerald-500/30"
                            : prop.state === "PENDING_APPROVAL"
                            ? "bg-amber-500/15 text-amber-300 border border-amber-500/30"
                            : "bg-rose-500/15 text-rose-300 border border-rose-500/30"
                        }`}
                      >
                        {prop.state}
                      </span>

                      <span className="font-mono text-slate-400">
                        {new Date(prop.created_at).toLocaleTimeString([], {
                          hour: "2-digit",
                          minute: "2-digit",
                        })}
                      </span>
                    </div>
                  </button>
                );
              })}
            </div>
          )}
        </div>
      </div>

      {/* 2. Immutable Event Stream Timeline */}
      <div className="lg:col-span-7 space-y-4">
        <div className="p-6 rounded-2xl bg-[#0C2340]/60 border border-slate-800/90 shadow-xl backdrop-blur-md flex flex-col justify-between">
          <div className="flex items-center justify-between pb-3 border-b border-slate-800/80">
            <div>
              <h3 className="text-sm font-bold text-slate-100 flex items-center gap-2">
                <span className="material-symbols-outlined text-purple-400">
                  fingerprint
                </span>
                Cryptographic Audit Log
              </h3>
              <p className="text-xs text-slate-400 mt-0.5">
                Append-only event chain verifying agent runs, evaluations, ledger reservations, and payment receipts
              </p>
            </div>

            {selectedProposal && (
              <span className="text-xs font-mono text-cyan-400 bg-cyan-500/10 px-2 py-1 rounded-lg border border-cyan-500/20">
                {timeline.length} Events Logged
              </span>
            )}
          </div>

          {errorMsg && (
            <div className="mt-3 p-3 rounded-xl bg-rose-950/40 border border-rose-500/40 text-xs text-rose-300 flex items-center gap-2">
              <span className="material-symbols-outlined text-base">error</span>
              <span>{errorMsg}</span>
            </div>
          )}

          {isLoadingAudit ? (
            <div className="py-20 text-center text-xs text-slate-400 flex flex-col items-center gap-2">
              <span className="material-symbols-outlined text-3xl animate-spin text-cyan-400">
                sync
              </span>
              Loading immutable audit events...
            </div>
          ) : !selectedProposal ? (
            <div className="py-20 text-center text-xs text-slate-500">
              Select a proposal on the left to inspect its audit trail.
            </div>
          ) : timeline.length === 0 ? (
            <div className="py-20 text-center text-xs text-slate-500">
              No audit events found for this proposal.
            </div>
          ) : (
            <div className="mt-5 space-y-4 max-h-[650px] overflow-y-auto pr-2">
              {timeline.map((event, index) => {
                let eventIcon = "fiber_manual_record";
                let eventColor = "text-cyan-400 bg-cyan-500/10 border-cyan-500/30";

                if (event.event_type.includes("POLICY")) {
                  eventIcon = "verified_user";
                  eventColor = "text-blue-400 bg-blue-500/10 border-blue-500/30";
                } else if (event.event_type.includes("BUDGET")) {
                  eventIcon = "account_balance_wallet";
                  eventColor = "text-purple-400 bg-purple-500/10 border-purple-500/30";
                } else if (event.event_type.includes("PAYMENT")) {
                  eventIcon = "payments";
                  eventColor = "text-emerald-400 bg-emerald-500/10 border-emerald-500/30";
                } else if (event.event_type.includes("APPROVAL")) {
                  eventIcon = "gavel";
                  eventColor = "text-amber-400 bg-amber-500/10 border-amber-500/30";
                }

                return (
                  <div key={event.id} className="relative pl-7 group">
                    {/* Vertical connecting line */}
                    {index !== timeline.length - 1 && (
                      <div className="absolute left-3 top-6 bottom-0 w-[1.5px] bg-slate-800 group-hover:bg-cyan-500/40 transition-colors" />
                    )}

                    {/* Node Dot */}
                    <div
                      className={`absolute left-0 top-1 w-6 h-6 rounded-lg ${eventColor} border flex items-center justify-center`}
                    >
                      <span className="material-symbols-outlined text-xs">
                        {eventIcon}
                      </span>
                    </div>

                    <div className="p-4 rounded-xl bg-slate-900/80 border border-slate-800 group-hover:border-slate-700 transition-all space-y-2">
                      <div className="flex items-center justify-between">
                        <span className="font-mono font-bold text-xs text-slate-200">
                          {event.event_type}
                        </span>
                        <span className="font-mono text-[10px] text-slate-400">
                          {new Date(event.created_at).toLocaleTimeString()}
                        </span>
                      </div>

                      <div className="flex flex-wrap items-center gap-2 text-[10px] font-mono text-slate-400">
                        <span>Actor: <span className="text-slate-300">{event.actor_type}</span></span>
                        <span>•</span>
                        <span>Aggregate: <span className="text-slate-300">{event.aggregate_type}</span></span>
                        {event.correlation_id && (
                          <>
                            <span>•</span>
                            <span>Corr: <span className="text-cyan-400">{event.correlation_id}</span></span>
                          </>
                        )}
                      </div>

                      {/* Payload Viewer */}
                      <div className="mt-2 p-2.5 rounded-lg bg-black/60 border border-slate-800/80 text-[11px] font-mono text-slate-300 relative group/code">
                        <div className="flex items-center justify-between text-[10px] text-slate-500 pb-1 mb-1 border-b border-slate-800">
                          <span>Payload Snapshot</span>
                          <button
                            onClick={() => handleCopyPayload(event.id, event.payload)}
                            className="text-cyan-400 hover:text-cyan-300 flex items-center gap-0.5"
                          >
                            <span className="material-symbols-outlined text-xs">
                              {copiedPayloadId === event.id ? "check" : "content_copy"}
                            </span>
                            {copiedPayloadId === event.id ? "Copied" : "Copy"}
                          </button>
                        </div>
                        <pre className="overflow-x-auto text-[10px] text-cyan-300/90 leading-tight">
                          {JSON.stringify(event.payload, null, 2)}
                        </pre>
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
