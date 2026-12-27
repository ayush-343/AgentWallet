"use client";

import { useCallback, useEffect, useState } from "react";
import { ApprovalsScreen } from "../components/ApprovalsScreen";
import { AuditScreen } from "../components/AuditScreen";
import { BudgetScreen } from "../components/BudgetScreen";
import { BuyScreen } from "../components/BuyScreen";
import { Dialog } from "../components/Dialog";
import { GuideDialog } from "../components/GuideDialog";
import { Header } from "../components/Header";
import { KeysScreen } from "../components/KeysScreen";
import { LoginScreen } from "../components/LoginScreen";
import { PolicyScreen } from "../components/PolicyScreen";
import { ResultsScreen } from "../components/ResultsScreen";
import { SetupScreen } from "../components/SetupScreen";
import { Sidebar } from "../components/Sidebar";
import { Button, Notice } from "../components/ui";
import { api, ApiError, type CreateAgentKeyInput } from "../lib/api";
import { goTo, SCREENS, useScreen } from "../lib/screens";
import {
  AgentApiKey,
  BudgetState,
  Policy,
  ProposalDetail,
  SessionInfo,
  UserProfile,
} from "../types";

/** A missing policy is a normal first-run state. Every other failure must be shown. */
function nullIfNotFound(err: unknown): null {
  if (err instanceof ApiError && err.status === 404) return null;
  throw err;
}

async function fetchDashboard() {
  const [policy, policies, keys, proposals, profile] = await Promise.all([
    api.getActivePolicy().catch(nullIfNotFound),
    api.listPolicies(),
    api.listAgentKeys(),
    api.listProposals(),
    api.getMyProfile(),
  ]);
  const budget = policy ? await api.getPolicyBudget(policy.id) : null;
  return { policy, policies, keys, proposals, profile, budget };
}

export default function HomePage() {
  const screen = useScreen();
  const [isMenuOpen, setIsMenuOpen] = useState(false);
  const [activePolicy, setActivePolicy] = useState<Policy | null>(null);
  const [allPolicies, setAllPolicies] = useState<Policy[]>([]);
  const [budget, setBudget] = useState<BudgetState | null>(null);
  const [agentKeys, setAgentKeys] = useState<AgentApiKey[]>([]);
  const [proposals, setProposals] = useState<ProposalDetail[]>([]);
  // A purchase opened from another screen. The Buy screen shows it with its steps.
  const [opened, setOpened] = useState<ProposalDetail | null>(null);

  // Who is signed in. Null until the API has answered.
  const [session, setSession] = useState<SessionInfo | null>(null);
  const isSignedIn = session?.signed_in ?? false;

  // User Profile & Onboarding State
  const [userProfile, setUserProfile] = useState<UserProfile | null>(null);
  const [showOnboarding, setShowOnboarding] = useState(false);
  const [showGuide, setShowGuide] = useState(false);

  const [isLoading, setIsLoading] = useState(true);
  // Without this, a failed first load would look like an empty wallet
  const [hasLoaded, setHasLoaded] = useState(false);
  const [resets, setResets] = useState(0);
  const [isAskingReset, setIsAskingReset] = useState(false);
  const [isResetting, setIsResetting] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const loadData = useCallback(
    () =>
      fetchDashboard()
        .then((data) => {
          setActivePolicy(data.policy);
          setAllPolicies(data.policies);
          setAgentKeys(data.keys);
          setProposals(data.proposals);
          setUserProfile(data.profile);
          setBudget(data.budget);
          setHasLoaded(true);
          setErrorMsg(null);
        })
        .catch((err: Error) => {
          if (err instanceof ApiError && err.status === 401) {
            setSession((current) => current && { ...current, signed_in: false });
          } else {
            setErrorMsg(err.message || "Could not load AgentWallet data.");
          }
        })
        .finally(() => setIsLoading(false)),
    []
  );

  const refresh = useCallback(() => {
    setIsLoading(true);
    return loadData();
  }, [loadData]);

  const loadSession = useCallback(
    () =>
      api
        .getSession()
        .then((info) => {
          setSession(info);
          setErrorMsg(null);
        })
        .catch((err: Error) => setErrorMsg(err.message)),
    []
  );

  const handleSignOut = async () => {
    try {
      await api.logout();
      await loadSession();
    } catch (err: any) {
      setErrorMsg(err.message || "Could not sign out.");
    }
  };

  const handleResetDemo = async () => {
    setIsResetting(true);
    setErrorMsg(null);
    try {
      await api.resetDemo();
      setOpened(null);
      setResets((count) => count + 1);
      await loadData();
    } catch (err: any) {
      setErrorMsg(err.message || "The demo could not be reset.");
    } finally {
      setIsResetting(false);
      setIsAskingReset(false);
    }
  };

  // The dialogs that call these two show the error themselves
  const handleCreateAgentKey = async (input: CreateAgentKeyInput) => {
    const created = await api.createAgentKey(input);
    await loadData();
    return created;
  };

  const handleRevokeAgentKey = async (keyId: string) => {
    await api.revokeAgentKey(keyId);
    await loadData();
  };

  const handleOnboardingComplete = (user: UserProfile, policy: Policy) => {
    setUserProfile(user);
    setActivePolicy(policy);
    setShowOnboarding(false);
    loadData();
  };

  useEffect(() => {
    loadSession();
  }, [loadSession]);

  useEffect(() => {
    if (isSignedIn) loadData();
  }, [isSignedIn, loadData]);

  // The braces matter: scrollTo can return a promise, and React would take it for a clean-up function
  useEffect(() => {
    window.scrollTo(0, 0);
  }, [screen]);

  if (!session) {
    return (
      <main className="min-h-dvh grid place-items-center p-6">
        {errorMsg ? (
          <Notice tone="bad" className="max-w-lg" action={<Button size="sm" onClick={loadSession}>Try again</Button>}>
            {errorMsg}
          </Notice>
        ) : (
          <p role="status" className="text-mute">Opening AgentWallet</p>
        )}
      </main>
    );
  }

  if (!session.signed_in) {
    return <LoginScreen session={session} onSignedIn={() => setSession({ ...session, signed_in: true })} />;
  }

  if (showOnboarding) {
    return (
      <SetupScreen
        onComplete={handleOnboardingComplete}
        onCancel={() => setShowOnboarding(false)}
        currentName={userProfile?.display_name ?? ""}
        paymentsSimulated={session.payments_simulated}
      />
    );
  }

  const openPurchase = (proposal: ProposalDetail) => {
    setOpened(proposal);
    goTo("buy");
  };

  return (
    <div className="min-h-dvh lg:pl-[232px]">
      <Sidebar
        screen={screen}
        waiting={proposals.filter((proposal) => proposal.state === "PENDING_APPROVAL").length}
        policy={activePolicy}
        isOpen={isMenuOpen}
        onClose={() => setIsMenuOpen(false)}
        onOpenGuide={() => setShowGuide(true)}
      />
      <Header
        title={SCREENS.find(({ id }) => id === screen)!.label}
        budget={budget}
        user={userProfile}
        paymentsSimulated={session.payments_simulated}
        isLoading={isLoading}
        onOpenMenu={() => setIsMenuOpen(true)}
        onRefresh={refresh}
        onNewSetup={() => setShowOnboarding(true)}
        onResetDemo={session.demo_mode ? () => setIsAskingReset(true) : undefined}
        onSignOut={handleSignOut}
      />

      <main className="mx-auto w-full max-w-[1400px] p-4 sm:p-6">
        {errorMsg && (
          <Notice tone="bad" className="mb-6" action={<Button size="sm" onClick={refresh}>Try again</Button>}>
            {errorMsg}
          </Notice>
        )}

        {(hasLoaded || isLoading) && (
          <>
            {/* Stays in place on other screens, so that an agent at work is not lost */}
            <div hidden={screen !== "buy"}>
              <BuyScreen
                key={`${opened?.id ?? "new"}-${resets}`}
                policy={activePolicy}
                budget={budget}
                agentKeys={agentKeys}
                opened={opened}
                isLoading={isLoading}
                onChanged={loadData}
                onClear={() => setOpened(null)}
              />
            </div>
            {screen === "approvals" && (
              <ApprovalsScreen proposals={proposals} budget={budget} isLoading={isLoading} onChanged={loadData} />
            )}
            {screen === "budget" && (
              <BudgetScreen policy={activePolicy} budget={budget} proposals={proposals} isLoading={isLoading} onOpen={openPurchase} />
            )}
            {/* Stays in place too, so that unsaved changes are not lost */}
            <div hidden={screen !== "policy"}>
              <PolicyScreen
                key={resets}
                activePolicy={activePolicy}
                allPolicies={allPolicies}
                proposals={proposals}
                isLoading={isLoading}
                onPolicyUpdated={loadData}
              />
            </div>
            {screen === "keys" && (
              <KeysScreen agentKeys={agentKeys} isLoading={isLoading} onCreateKey={handleCreateAgentKey} onRevokeKey={handleRevokeAgentKey} />
            )}
            {screen === "audit" && <AuditScreen proposals={proposals} isLoading={isLoading} onOpen={openPurchase} />}
            {screen === "results" && <ResultsScreen />}
          </>
        )}
      </main>

      {showGuide && <GuideDialog onClose={() => setShowGuide(false)} />}
      {isAskingReset && (
        <Dialog
          title="Reset the demo?"
          onClose={() => setIsAskingReset(false)}
          actions={
            <>
              <Button look="danger" onClick={handleResetDemo} busy={isResetting && "Resetting"}>Delete everything and reset</Button>
              <Button onClick={() => setIsAskingReset(false)} disabled={isResetting}>Keep my data</Button>
            </>
          }
        >
          <p>This deletes every purchase, policy, key and audit record, and loads the demo data again. It cannot be undone.</p>
        </Dialog>
      )}
    </div>
  );
}
