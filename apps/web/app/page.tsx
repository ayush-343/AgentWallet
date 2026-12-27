"use client";

import { useCallback, useEffect, useState } from "react";
import { AgentKeysTab } from "../components/AgentKeysTab";
import { AgentProcurementTab } from "../components/AgentProcurementTab";
import { AuditTrailTab } from "../components/AuditTrailTab";
import { Header } from "../components/Header";
import { IntegrationGuideModal } from "../components/IntegrationGuideModal";
import { LoginScreen } from "../components/LoginScreen";
import { OnboardingWizard } from "../components/OnboardingWizard";
import { OverviewTab } from "../components/OverviewTab";
import { PolicyEditorTab } from "../components/PolicyEditorTab";
import { NavTab, Sidebar } from "../components/Sidebar";
import { api, ApiError } from "../lib/api";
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
  const [activeTab, setActiveTab] = useState<NavTab>("overview");
  const [isSidebarCollapsed, setIsSidebarCollapsed] = useState(false);
  const [activePolicy, setActivePolicy] = useState<Policy | null>(null);
  const [allPolicies, setAllPolicies] = useState<Policy[]>([]);
  const [budget, setBudget] = useState<BudgetState | null>(null);
  const [agentKeys, setAgentKeys] = useState<AgentApiKey[]>([]);
  const [proposals, setProposals] = useState<ProposalDetail[]>([]);
  const [selectedProposalForInspection, setSelectedProposalForInspection] =
    useState<ProposalDetail | null>(null);

  // Who is signed in. Null until the API has answered.
  const [session, setSession] = useState<SessionInfo | null>(null);
  const isSignedIn = session?.signed_in ?? false;

  // User Profile & Onboarding State
  const [userProfile, setUserProfile] = useState<UserProfile | null>(null);
  const [showOnboarding, setShowOnboarding] = useState(false);
  const [showGuideModal, setShowGuideModal] = useState(false);

  const [isLoading, setIsLoading] = useState(true);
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

  const handleResetDemo = useCallback(async () => {
    if (
      !confirm(
        "Delete every purchase, policy, key and audit record, and load the demo data again?"
      )
    ) {
      return;
    }
    setIsResetting(true);
    setErrorMsg(null);
    try {
      await api.resetDemo();
      await loadData();
    } catch (err: any) {
      setErrorMsg(err.message || "Failed to reset state");
    } finally {
      setIsResetting(false);
    }
  }, [loadData]);

  const handleCreateAgentKey = async (payload: {
    name: string;
    allowed_categories: string[];
    max_tx_amount_paise?: number | null;
  }) => {
    try {
      const created = await api.createAgentKey(payload);
      await loadData();
      return created;
    } catch (err: any) {
      setErrorMsg(err.message || "Failed to create agent key");
      return null;
    }
  };

  const handleRevokeAgentKey = async (keyId: string) => {
    try {
      await api.revokeAgentKey(keyId);
      await loadData();
    } catch (err: any) {
      setErrorMsg(err.message || "Failed to revoke agent key");
    }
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

  const pendingApprovalsCount = proposals.filter(
    (p) => p.state === "PENDING_APPROVAL"
  ).length;

  if (!session) {
    return (
      <main className="min-h-screen flex items-center justify-center p-4 text-sm text-slate-300">
        {errorMsg ? (
          <div role="alert" className="max-w-md space-y-4 text-center">
            <p>{errorMsg}</p>
            <button
              onClick={loadSession}
              className="px-4 py-2 rounded-xl font-semibold text-slate-950 bg-cyan-400 hover:bg-cyan-300 transition-colors"
            >
              Try again
            </button>
          </div>
        ) : (
          <p role="status">Opening AgentWallet...</p>
        )}
      </main>
    );
  }

  if (!session.signed_in) {
    return (
      <LoginScreen
        session={session}
        onSignedIn={() => setSession({ ...session, signed_in: true })}
      />
    );
  }

  if (showOnboarding) {
    return (
      <OnboardingWizard
        onComplete={handleOnboardingComplete}
        onCancel={() => setShowOnboarding(false)}
        currentName={userProfile?.display_name ?? ""}
        paymentsSimulated={session.payments_simulated}
      />
    );
  }

  return (
    <div className="min-h-screen bg-[#070B14] text-slate-100 flex">
      {/* 1. Left Collapsible Sidebar */}
      <Sidebar
        activeTab={activeTab}
        setActiveTab={(tab) => {
          setActiveTab(tab);
          setSelectedProposalForInspection(null);
        }}
        isCollapsed={isSidebarCollapsed}
        setIsCollapsed={setIsSidebarCollapsed}
        activePolicy={activePolicy}
        pendingApprovalsCount={pendingApprovalsCount}
        onResetDemo={session.demo_mode ? handleResetDemo : undefined}
        paymentsSimulated={session.payments_simulated}
        onOpenGuide={() => setShowGuideModal(true)}
        isResetting={isResetting}
      />

      {/* 2. Main Content Area */}
      <div
        className={`flex-1 flex flex-col min-w-0 transition-all duration-300 ${
          isSidebarCollapsed ? "ml-20" : "ml-64"
        }`}
      >
        {/* Top Header */}
        <Header
          activeTab={activeTab}
          activePolicy={activePolicy}
          budgetState={budget}
          userProfile={userProfile}
          onRefresh={refresh}
          onOpenGuide={() => setShowGuideModal(true)}
          onStartNewSetup={() => setShowOnboarding(true)}
          onSignOut={handleSignOut}
          paymentsSimulated={session.payments_simulated}
          isLoading={isLoading}
        />

        {/* Dynamic Tab Body */}
        <main className="flex-1 p-6 max-w-7xl w-full mx-auto space-y-6">
          {errorMsg && (
            <div className="p-4 rounded-2xl bg-rose-950/40 border border-rose-500/40 text-xs text-rose-300 flex items-center justify-between shadow-lg">
              <div className="flex items-center gap-2">
                <span className="material-symbols-outlined text-rose-400">error</span>
                <span>{errorMsg}</span>
              </div>
              <button
                onClick={refresh}
                className="px-3 py-1.5 rounded-lg bg-rose-800/60 hover:bg-rose-700 text-white font-mono text-xs transition-colors"
              >
                Retry
              </button>
            </div>
          )}

          {activeTab === "overview" && (
            <OverviewTab
              activePolicy={activePolicy}
              budgetState={budget}
              proposals={proposals}
              onNavigateTab={setActiveTab}
              onOpenProposal={(prop) => {
                setSelectedProposalForInspection(prop);
                setActiveTab("procurement");
              }}
            />
          )}

          {activeTab === "procurement" && (
            <AgentProcurementTab
              activePolicy={activePolicy}
              agentKeys={agentKeys}
              proposals={proposals}
              onActionComplete={loadData}
              initialSelectedProposal={selectedProposalForInspection}
            />
          )}

          {activeTab === "agent_keys" && (
            <AgentKeysTab
              agentKeys={agentKeys}
              onCreateKey={handleCreateAgentKey}
              onRevokeKey={handleRevokeAgentKey}
              isLoading={isLoading}
            />
          )}

          {activeTab === "policy" && (
            <PolicyEditorTab
              activePolicy={activePolicy}
              allPolicies={allPolicies}
              onPolicyUpdated={loadData}
            />
          )}

          {activeTab === "audit" && (
            <AuditTrailTab proposals={proposals} />
          )}
        </main>
      </div>

      {/* 3. Global Integration Guide Modal */}
      <IntegrationGuideModal
        isOpen={showGuideModal}
        onClose={() => setShowGuideModal(false)}
      />
    </div>
  );
}
