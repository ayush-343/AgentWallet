import type {
  AgentApiKey,
  AgentRun,
  ApprovalDecision,
  AuditEvent,
  AuditVerification,
  BudgetState,
  CatalogItem,
  CheckoutResponse,
  ModelOption,
  ModelProvider,
  PaymentVerifyResponse,
  Policy,
  ProposalDetail,
  ProposalState,
  SessionInfo,
  UserProfile,
} from "../types";

const LOCAL_HOSTS = ["localhost", "127.0.0.1"];

/**
 * localhost and 127.0.0.1 are the same computer but different sites to a browser, which would
 * then withhold the sign-in cookie. So a local API is called by the name the page was opened with.
 */
export function apiBaseUrl(configured: string, pageHost: string | undefined): string {
  const url = new URL(configured);
  if (pageHost && LOCAL_HOSTS.includes(pageHost) && LOCAL_HOSTS.includes(url.hostname)) {
    url.hostname = pageHost;
  }
  return url.href.replace(/\/+$/, "");
}

const BASE_URL = apiBaseUrl(
  process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000/api/v1",
  typeof window === "undefined" ? undefined : window.location.hostname
);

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
      credentials: "include",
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

export interface RunAgentInput {
  policyId: string;
  request: string;
  /** Pick the run's id to follow its steps while it works. */
  runId?: string;
  provider?: ModelProvider;
  agentKeyId?: string;
  /** Buy exactly this, so no model has to choose. */
  itemId?: string;
  quantity?: number;
}

const PAGE_SIZE = 100;

/** Every purchase, newest first. The API gives them in pages. */
async function listProposals(): Promise<ProposalDetail[]> {
  const found = new Map<string, ProposalDetail>();
  for (let offset = 0; ; offset += PAGE_SIZE) {
    const page = await get<ProposalDetail[]>(`/proposals?limit=${PAGE_SIZE}&offset=${offset}`);
    page.forEach((proposal) => found.set(proposal.id, proposal));
    if (page.length < PAGE_SIZE) return [...found.values()];
  }
}

export const api = {
  // Policies and budget
  getActivePolicy: () => get<Policy>("/policies/active"),
  listPolicies: () => get<Policy[]>("/policies"),
  getPolicyBudget: (policyId: string) => get<BudgetState>(`/policies/${policyId}/budget`),
  createPolicy: (policy: Partial<Policy>) => post<Policy>("/policies", policy),
  activatePolicy: (policyId: string) => post<Policy>(`/policies/${policyId}/activate`),

  // Agent keys
  listCatalog: () => get<CatalogItem[]>("/catalog"),
  listAgentKeys: () => get<AgentApiKey[]>("/agent-keys"),
  createAgentKey: (input: CreateAgentKeyInput) => post<AgentApiKey>("/agent-keys", input),
  revokeAgentKey: (keyId: string) => request<void>("DELETE", `/agent-keys/${keyId}`),

  // Agent runs and proposals
  runAgent: ({ policyId, request, ...options }: RunAgentInput) =>
    post<{ run_id: string; proposal_id: string | null }>("/agent/runs", {
      policy_id: policyId,
      request,
      run_id: options.runId,
      provider: options.provider,
      agent_key_id: options.agentKeyId,
      catalog_item_id: options.itemId,
      quantity: options.quantity,
    }),
  getRun: (runId: string) => get<AgentRun>(`/agent/runs/${runId}`),
  listModels: () => get<ModelOption[]>("/agent/models"),
  listProposals,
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
  simulatePayment: (proposalId: string, outcome: "success" | "failure") =>
    post<ProposalDetail>(`/proposals/${proposalId}/simulate-payment`, { outcome }),

  // Audit log
  verifyAuditLog: () => get<AuditVerification>("/audit/verify"),

  // Session and demo
  getSession: () => get<SessionInfo>("/auth/session"),
  login: (password: string) => post<UserProfile>("/auth/login", { password }),
  logout: () => post<void>("/auth/logout"),
  getMyProfile: () => get<UserProfile>("/users/me"),
  updateMyProfile: (displayName: string) =>
    request<UserProfile>("PATCH", "/users/me", { display_name: displayName }),
  resetDemo: () => post<{ status: string; message: string }>("/demo/reset"),
};
