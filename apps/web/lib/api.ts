import type {
  AgentApiKey,
  AgentRunResponse,
  ApprovalDecision,
  AuditEvent,
  BudgetState,
  CheckoutResponse,
  PaymentVerifyResponse,
  Policy,
  ProposalDetail,
  ProposalState,
  UserProfile,
} from "../types";

const BASE_URL = (
  process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000/api/v1"
).replace(/\/+$/, "");

/** Any failed API call. `status` is 0 when the API could not be reached at all. */
export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly requestId?: string;

  constructor(message: string, status: number, code: string, requestId?: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.requestId = requestId;
  }
}

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${BASE_URL}${path}`, {
      method,
      cache: "no-store",
      headers: body === undefined ? undefined : { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new ApiError(
      `Can't reach the AgentWallet API at ${BASE_URL}. Check that it is running.`,
      0,
      "NETWORK_ERROR"
    );
  }

  if (response.status === 204) return undefined as T;

  const payload = await response.json().catch(() => null);
  if (!response.ok) {
    const error = payload?.error;
    throw new ApiError(
      error?.message ?? `AgentWallet API returned ${response.status}.`,
      response.status,
      error?.code ?? "HTTP_ERROR",
      error?.request_id
    );
  }
  return payload as T;
}

const get = <T>(path: string) => request<T>("GET", path);
const post = <T>(path: string, body?: unknown) => request<T>("POST", path, body);

export interface ApprovalResult {
  proposal_id: string;
  decision: ApprovalDecision;
  state: ProposalState;
  reason: string | null;
  decided_at: string;
}

export interface CreateAgentKeyInput {
  name: string;
  allowed_categories: string[];
  max_tx_amount_paise?: number | null;
}

export const api = {
  // Policies and budget
  getActivePolicy: () => get<Policy>("/policies/active"),
  listPolicies: () => get<Policy[]>("/policies"),
  getPolicyBudget: (policyId: string) => get<BudgetState>(`/policies/${policyId}/budget`),
  createPolicy: (policy: Partial<Policy>) => post<Policy>("/policies", policy),
  activatePolicy: (policyId: string) => post<Policy>(`/policies/${policyId}/activate`),

  // Agent keys
  listAgentKeys: () => get<AgentApiKey[]>("/agent-keys"),
  createAgentKey: (input: CreateAgentKeyInput) => post<AgentApiKey>("/agent-keys", input),
  revokeAgentKey: (keyId: string) => request<void>("DELETE", `/agent-keys/${keyId}`),

  // Agent runs and proposals
  runAgent: (
    policyId: string,
    requestText: string,
    provider?: string,
    catalogItemId?: string,
    agentKeyId?: string,
    isPriceSurge = false
  ) =>
    post<AgentRunResponse>("/agent/runs", {
      policy_id: policyId,
      request: requestText,
      provider,
      catalog_item_id: catalogItemId,
      agent_key_id: agentKeyId,
      is_price_surge: isPriceSurge,
    }),
  listProposals: () => get<ProposalDetail[]>("/proposals"),
  getProposal: (proposalId: string) => get<ProposalDetail>(`/proposals/${proposalId}`),
  approveProposal: (proposalId: string, reason: string) =>
    post<ApprovalResult>(`/proposals/${proposalId}/approve`, { reason }),
  rejectProposal: (proposalId: string, reason: string) =>
    post<ApprovalResult>(`/proposals/${proposalId}/reject`, { reason }),
  getProposalAudit: (proposalId: string) => get<AuditEvent[]>(`/proposals/${proposalId}/audit`),

  // Payments
  createCheckout: (proposalId: string) =>
    post<CheckoutResponse>(`/proposals/${proposalId}/checkout`),
  verifyPayment: (proposalId: string, paymentId: string, orderId: string, signature: string) =>
    post<PaymentVerifyResponse>("/payments/verify", {
      proposal_id: proposalId,
      razorpay_payment_id: paymentId,
      razorpay_order_id: orderId,
      razorpay_signature: signature,
    }),

  // Session and demo
  initSession: (input: { display_name: string; email: string; organization?: string }) =>
    post<UserProfile>("/auth/session", input),
  getMyProfile: () => get<UserProfile>("/users/me"),
  resetDemo: () => post<{ status: string; message: string }>("/demo/reset"),
};
