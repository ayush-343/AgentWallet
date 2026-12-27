export type PolicyStatus = "DRAFT" | "ACTIVE" | "ARCHIVED" | "EXPIRED";
export type ProposalState =
  | "DRAFT"
  | "SUBMITTED"
  | "APPROVED"
  | "PENDING_APPROVAL"
  | "DENIED"
  | "CHECKOUT_CREATED"
  | "PAYMENT_PENDING"
  | "PAID"
  | "PAYMENT_FAILED"
  | "EXPIRED"
  | "REJECTED";

export type PolicyDecision = "APPROVE" | "REQUIRE_APPROVAL" | "DENY";
export type ApprovalDecision = "APPROVED" | "REJECTED";
export type ActorType = "USER" | "AGENT" | "POLICY_ENGINE" | "SYSTEM" | "WEBHOOK";
export type AggregateType =
  | "POLICY"
  | "PROPOSAL"
  | "EVALUATION"
  | "APPROVAL"
  | "PAYMENT"
  | "LEDGER"
  | "AGENT_RUN"
  | "AGENT_KEY";

export interface CategoryEnvelope {
  id?: string;
  policy_id?: string;
  category_code: string;
  name: string;
  allocated_paise: number;
  recurring_period: string;
  per_tx_limit_paise: number;
  auto_approve_threshold_paise: number;
  is_active: boolean;
  spent_paise?: number;
  reserved_paise?: number;
  available_paise?: number;
}

export interface AgentApiKey {
  id: string;
  name: string;
  key_prefix: string;
  raw_key?: string;
  allowed_categories: string[];
  max_tx_amount_paise: number | null;
  is_active: boolean;
  last_used_at: string | null;
  created_at: string;
  expires_at: string | null;
}

export interface Policy {
  id: string;
  user_id: string;
  name: string;
  version: number;
  status: PolicyStatus;
  purpose: string;
  currency: string;
  total_limit_paise: number;
  daily_limit_paise: number;
  per_transaction_limit_paise: number;
  approval_threshold_paise: number;
  allowed_categories: string[];
  blocked_categories: string[];
  allowed_merchant_ids: string[];
  new_merchant_requires_approval: boolean;
  min_trust_score_auto_approve: number;
  expires_at: string | null;
  rule_snapshot: Record<string, any>;
  envelopes?: CategoryEnvelope[];
  created_at: string;
  updated_at: string;
}

export interface BudgetState {
  policy_id: string;
  total_limit_paise: number;
  daily_limit_paise: number;
  per_transaction_limit_paise: number;
  total_reserved_paise: number;
  total_captured_paise: number;
  total_committed_paise: number;
  available_budget_paise: number;
  daily_spent_paise: number;
  daily_remaining_paise: number;
  envelopes?: CategoryEnvelope[];
}


export interface CatalogItem {
  id: string;
  merchant_id: string;
  merchant_name: string;
  name: string;
  category: string;
  amount_paise: number;
  currency: string;
  trust_inputs: {
    is_verified_merchant?: boolean;
    is_high_risk_category?: boolean;
  };
}

export interface RuleTraceItem {
  rule_name: string;
  passed: boolean;
  decision: PolicyDecision;
  reason_code: string | null;
  details?: Record<string, any>;
}

export type ModelProvider = "ollama" | "claude" | "deterministic";

/** Who can read a request, and whether it is ready to use. */
export interface ModelOption {
  provider: ModelProvider;
  model: string | null;
  is_default: boolean;
  ready: boolean;
  note: string | null;
}

/** One model call, one tool call, or the moment keyword matching took over. */
export interface AgentStep {
  position: number;
  kind: "model" | "tool" | "fallback";
  name: string;
  input: Record<string, any>;
  output: Record<string, any>;
  duration_ms: number;
  input_tokens: number | null;
  output_tokens: number | null;
}

/** An item the policy would allow, after a purchase was denied. */
export interface Suggestion {
  item_id: string;
  item_name: string;
  quantity: number;
  amount_paise: number;
  decision: PolicyDecision;
}

/** A run and its steps so far. It may still be working. */
export interface AgentRun {
  run_id: string;
  state: "CREATED" | "EVALUATED" | "COMPLETED" | "FAILED";
  request: string;
  provider: ModelProvider | "caller";
  model: string | null;
  answer: string | null;
  suggestion: Suggestion | null;
  steps: AgentStep[];
  proposal_id: string | null;
  created_at: string;
}

export interface PolicyEvaluationSummary {
  decision: PolicyDecision;
  reason_codes: string[];
  explanations: string[];
  rule_trace: RuleTraceItem[];
  risk_score: number;
  trust_score: number;
  created_at: string;
}

export interface ApprovalSummary {
  decision: ApprovalDecision;
  reason: string | null;
  decided_at: string;
}

export interface PaymentSummary {
  order_id: string | null;
  payment_id: string | null;
  status: string;
  simulated: boolean;
}

export interface ProposalDetail {
  id: string;
  run_id: string;
  policy_id: string;
  user_id: string;
  catalog_item_id: string;
  item_snapshot: Record<string, any>;
  purpose_snapshot: string;
  quantity: number;
  amount_paise: number;
  currency: string;
  agent_rationale: string;
  state: ProposalState;
  created_at: string;
  updated_at: string;
  evaluation?: PolicyEvaluationSummary | null;
  approval?: ApprovalSummary | null;
  payment?: PaymentSummary | null;
}

export interface CheckoutResponse {
  proposal_id: string;
  order_id: string;
  amount_paise: number;
  currency: string;
  key_id: string;
  receipt: string;
  item_name: string;
  notes: Record<string, string>;
  simulated: boolean;
}

export interface PaymentVerifyResponse {
  proposal_id: string;
  payment_id: string;
  order_id: string;
  state: ProposalState;
  status: string;
  amount_paise: number;
  currency: string;
}

export interface AuditVerification {
  valid: boolean;
  count: number;
  head_hash: string;
  problem: {
    kind: "ALTERED" | "MISSING" | "UNSIGNED";
    sequence: number | null;
    message: string;
  } | null;
}

export interface AuditEvent {
  id: string;
  sequence: number | null;
  hash: string | null;
  aggregate_type: AggregateType;
  aggregate_id: string;
  event_type: string;
  actor_type: ActorType;
  actor_id: string | null;
  correlation_id: string | null;
  payload: Record<string, any>;
  created_at: string;
}

export interface SessionInfo {
  signed_in: boolean;
  demo_mode: boolean;
  demo_password: string | null;
  payments_simulated: boolean;
}

export interface UserProfile {
  id: string;
  email: string;
  display_name: string;
  created_at: string;
}

