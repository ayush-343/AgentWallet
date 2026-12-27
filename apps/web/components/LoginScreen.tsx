"use client";

import { useRef, useState, type FormEvent } from "react";
import { api, ApiError } from "../lib/api";
import type { SessionInfo } from "../types";
import { Icon } from "./icons";
import { Button, Field, Input, Notice, Panel } from "./ui";

interface LoginScreenProps {
  session: SessionInfo;
  onSignedIn: () => void;
}

export function LoginScreen({ session, onSignedIn }: LoginScreenProps) {
  const [password, setPassword] = useState(session.demo_password ?? "");
  const [isShown, setIsShown] = useState(false);
  const [isSigningIn, setIsSigningIn] = useState(false);
  const [wrongPassword, setWrongPassword] = useState<string | null>(null);
  const [failure, setFailure] = useState<string | null>(null);
  const formRef = useRef<HTMLFormElement>(null);

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    setIsSigningIn(true);
    setWrongPassword(null);
    setFailure(null);
    try {
      await api.login(password);
      onSignedIn();
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        setWrongPassword(`${err.message} Check it and try again.`);
        formRef.current?.querySelector("input")?.focus();
      } else {
        setFailure(err instanceof Error ? err.message : "Could not sign in. Try again.");
      }
      setIsSigningIn(false);
    }
  };

  return (
    <main className="min-h-dvh flex flex-col items-center justify-center px-4 py-10">
      <div className="w-full max-w-[420px]">
        <div className="mb-8 text-center">
          <Icon name="wallet" className="mx-auto size-11 text-blue" />
          <h1 className="mt-3 text-3xl font-bold tracking-display">AgentWallet</h1>
          <p className="mt-1.5 text-lg text-mute">Agents buy. The wallet decides.</p>
        </div>

        <Panel aria-labelledby="sign-in-title" className="p-6 sm:p-8">
          <h2 id="sign-in-title" className="text-xl font-semibold tracking-heading">Sign in</h2>
          <p className="mt-1.5 text-body">
            Only you can approve purchases, change limits and create agent keys. Agents use their own keys and
            cannot sign in here.
          </p>

          <form ref={formRef} onSubmit={handleSubmit} className="mt-6 space-y-5">
            <Field
              id="password"
              label="Owner password"
              error={wrongPassword}
              help={
                session.demo_password
                  ? "This is a demo with sample data, so the password is filled in for you."
                  : "It is the OWNER_PASSWORD from the server's settings."
              }
            >
              <div className="relative">
                <Input
                  id="password"
                  type={isShown ? "text" : "password"}
                  autoComplete="current-password"
                  autoCapitalize="none"
                  spellCheck={false}
                  autoFocus
                  required
                  value={password}
                  onChange={(event) => setPassword(event.target.value)}
                  aria-invalid={Boolean(wrongPassword)}
                  aria-describedby="password-help"
                  className="!pr-20"
                />
                <button
                  type="button"
                  onClick={() => setIsShown(!isShown)}
                  aria-label={isShown ? "Hide the password" : "Show the password"}
                  aria-controls="password"
                  className="absolute inset-y-px right-px w-[68px] rounded text-sm font-semibold text-blue hover:text-blue-dark hover:bg-blue-tint transition-colors duration-150"
                >
                  {isShown ? "Hide" : "Show"}
                </button>
              </div>
            </Field>

            {failure && <Notice tone="bad">{failure}</Notice>}

            <Button look="primary" type="submit" className="w-full" busy={isSigningIn && "Signing in"} disabled={!password}>
              Sign in
            </Button>
          </form>
        </Panel>
      </div>
    </main>
  );
}
