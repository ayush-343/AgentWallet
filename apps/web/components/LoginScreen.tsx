"use client";

import { FormEvent, useState } from "react";
import { api } from "../lib/api";
import { SessionInfo } from "../types";

interface LoginScreenProps {
  session: SessionInfo;
  onSignedIn: () => void;
}

export function LoginScreen({ session, onSignedIn }: LoginScreenProps) {
  const [password, setPassword] = useState(session.demo_password ?? "");
  const [isSigningIn, setIsSigningIn] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    setIsSigningIn(true);
    setErrorMsg(null);
    try {
      await api.login(password);
      onSignedIn();
    } catch (err: any) {
      setErrorMsg(err.message || "Could not sign in.");
      setIsSigningIn(false);
    }
  };

  return (
    <main className="min-h-screen flex items-center justify-center p-4">
      <form
        onSubmit={handleSubmit}
        className="w-full max-w-sm p-7 rounded-2xl bg-[#0C2340]/60 border border-slate-800/90 shadow-2xl space-y-5"
      >
        <div className="flex items-center gap-3">
          <span className="material-symbols-outlined text-2xl text-cyan-400">
            account_balance_wallet
          </span>
          <h1 className="text-lg font-bold text-slate-100">Sign in to AgentWallet</h1>
        </div>
        <p className="text-sm text-slate-300 leading-relaxed">
          Only you can approve purchases, change limits and create agent keys. Agents use their own
          keys and cannot sign in here.
        </p>

        <div className="space-y-1.5">
          <label htmlFor="password" className="block text-xs font-semibold text-slate-300">
            Owner password
          </label>
          <input
            id="password"
            type="password"
            autoComplete="current-password"
            autoFocus
            required
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            aria-describedby="password-help"
            className="w-full px-3.5 py-2.5 rounded-xl bg-slate-950 border border-slate-700 focus:border-cyan-400 focus:outline-none focus:ring-1 focus:ring-cyan-400 text-sm text-slate-100"
          />
          <p id="password-help" className="text-xs text-slate-400">
            {session.demo_password
              ? "This is a demo with sample data, so the password is filled in for you."
              : "It is the OWNER_PASSWORD from the server's settings."}
          </p>
        </div>

        {errorMsg && (
          <p
            role="alert"
            className="p-3 rounded-xl bg-rose-950/40 border border-rose-500/40 text-xs text-rose-300"
          >
            {errorMsg}
          </p>
        )}

        <button
          type="submit"
          disabled={isSigningIn || !password}
          className="w-full py-2.5 rounded-xl text-sm font-bold text-slate-950 bg-cyan-400 hover:bg-cyan-300 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-cyan-300 disabled:opacity-50 transition-colors"
        >
          {isSigningIn ? "Signing in..." : "Sign in"}
        </button>
      </form>
    </main>
  );
}
