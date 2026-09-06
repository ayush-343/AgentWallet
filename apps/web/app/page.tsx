"use client";

import { useCallback, useEffect, useState } from "react";
import { AgentKeysTab } from "../components/AgentKeysTab";
import { AgentProcurementTab } from "../components/AgentProcurementTab";
import { AuditTrailTab } from "../components/AuditTrailTab";
import { Header } from "../components/Header";
import { IntegrationGuideModal } from "../components/IntegrationGuideModal";
import { OnboardingWizard } from "../components/OnboardingWizard";
import { OverviewTab } from "../components/OverviewTab";
import { PolicyEditorTab } from "../components/PolicyEditorTab";
import { NavTab, Sidebar } from "../components/Sidebar";
import { api } from "../lib/api";
import { AgentApiKey, BudgetState, Policy, ProposalDetail, UserProfile } from "../types";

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

  // User Profile & Onboarding State
  const [userProfile, setUserProfile] = useState<UserProfile | null>(null);
  const [showOnboarding, setShowOnboarding] = useState(false);
  const [showGuideModal, setShowGuideModal] = useState(false);

  const [isLoading, setIsLoading] = useState(true);
  const [isResetting, setIsResetting] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  // Initialize user profile from localStorage on mount
  useEffect(() => {
    try {
      const stored = localStorage.getItem("agentwallet_user_session");
      if (stored) {
        setUserProfile(JSON.parse(stored));
      }
    } catch {
      // ignore parse errors
    }
  }, []);

  const loadData = useCallback(async () => {
    setIsLoading(true);
    setErrorMsg(null);
    try {
      // 1. Load active policy and all policy versions
      let policyRes: Policy | null = null;
      try {
        policyRes = await api.getActivePolicy();
        setActivePolicy(policyRes);
      } catch (err: any) {
        // If 404, user hasn't created a policy yet
        setActivePolicy(null);
      }

      const policiesRes = await api.listPolicies().catch(() => []);
      setAllPolicies(policiesRes);

      // 2. Load policy budget
      if (policyRes) {
        const budgetRes = await api.getPolicyBudget(policyRes.id);
        setBudget(budgetRes);
      } else {
        setBudget(null);
      }

      // 3. Load Agent API Keys
      const keysRes = await api.listAgentKeys().catch(() => []);
      setAgentKeys(keysRes);

      // 4. Load proposals
      const proposalsRes = await api.listProposals().catch(() => []);
      setProposals(proposalsRes);

      // 5. Load user profile if not cached
      if (!userProfile) {
        const profile = await api.getMyProfile().catch(() => null);
        if (profile) {
          setUserProfile(profile);
          localStorage.setItem("agentwallet_user_session", JSON.stringify(profile));
        }
      }
    } catch (err: any) {
      setErrorMsg(
        err.message ||
          "Failed to connect to AgentWallet API. Ensure backend services/api is running on port 8000."
      );
    } finally {
      setIsLoading(false);
    }
  }, [userProfile]);

  const handleResetDemo = useCallback(async () => {
    if (
      !confirm(
        "Restore initial financial policy, category envelopes, and baseline transaction history?"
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
    loadData();
  }, [loadData]);

  const pendingApprovalsCount = proposals.filter(
    (p) => p.state === "PENDING_APPROVAL"
  ).length;

  if (showOnboarding) {
    return (
      <OnboardingWizard
        onComplete={handleOnboardingComplete}
        defaultRazorpayKey={process.env.NEXT_PUBLIC_RAZORPAY_KEY_ID || "rzp_test_TSlII0wBZMZ4Kk"}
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
        onResetDemo={handleResetDemo}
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
          onRefresh={loadData}
          onOpenGuide={() => setShowGuideModal(true)}
          onStartNewSetup={() => setShowOnboarding(true)}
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
                onClick={loadData}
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
            <AuditTrailTab proposals={proposals} onRefresh={loadData} />
          )}
        </main>
      </div>

      {/* 3. Global Integration Guide Modal */}
      <IntegrationGuideModal
        isOpen={showGuideModal}
        onClose={() => setShowGuideModal(false)}
        agentKeyPrefix={agentKeys[0]?.key_prefix || "agw_live_k8s_autoscaler..."}
      />
    </div>
  );
}
