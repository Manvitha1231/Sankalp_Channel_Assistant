/** API contracts consumed by the browser. Python remains the rule authority. */
type ReviewKey = "claims" | "inventory" | "schemes";
type TabName = ReviewKey | "overview" | "audit";
type Task = ReviewKey | "batch";
interface SourceRef {
  file: string;
  row?: number;
  rows?: number[];
  filter?: string;
}
interface Check {
  name: string;
  status: string;
  detail: string;
  source: string;
  supplied_packs?: number;
  earlier_claimed_packs?: number;
  excess_packs?: number;
}
interface ClaimInput {
  batch_no: string;
  qty: number | null;
  unit?: string;
  conversion?: string;
  invoice_no?: string;
}
interface PriorClaim {
  claim_no: string;
  claim_date: string;
  qty_claimed: number;
  status: string;
  credit_note_no?: string;
}
interface BaseItem {
  batch_no?: string;
  sku_code?: string;
  claim_no?: string;
  checks?: Check[];
  input?: ClaimInput;
  evidence?: SourceRef[];
}
interface ClaimItem extends BaseItem {
  product?: string;
  status?: string;
  expiry_date?: string;
  requested_value_inr?: number;
  batch_candidate?: string;
  prior_claims?: PriorClaim[];
}
interface InventoryBatch {
  batch_no: string;
  qty: number;
  expiry_date: string;
  rsl_pct: number | null;
  eligible: boolean;
}
interface DonorCandidate {
  donor: string;
  candidate_packs: number;
  candidate_value_inr: number;
  evidence: SourceRef[];
}
interface InventoryItem extends BaseItem {
  product: string;
  sku_code: string;
  qty_on_hand: number;
  months_cover: number | null;
  zero_stock: boolean;
  overstock: boolean;
  candidates: DonorCandidate[];
  batches: InventoryBatch[];
  evidence: SourceRef[];
}
interface SchemeItem extends BaseItem {
  product: string;
  sku_code: string;
  sales_inr: number;
  free_goods_inr: number;
  free_goods_pct: number | null;
  evidence: SourceRef[];
}
interface InventoryMetrics {
  zero_stock_skus: number;
  sku_count: number;
  stock_value_inr: number;
  below_rsl_screen_inr: number;
  overstock_skus: number;
}
interface SchemeMetrics {
  sales_inr: number;
  free_goods_inr: number;
  free_goods_pct: number;
  excess_benchmark_inr: number;
  last_month_sales_pct: number;
  final_nine_days_sales_pct: number;
}
interface ReviewResult<I extends BaseItem = BaseItem, M = unknown> {
  task: Task;
  status: string;
  summary: string;
  owner: string;
  snapshot_date: string;
  trace: string[];
  model_calls: number;
  latency_ms: number;
  token_usage: {
    total_tokens?: number;
    input_tokens?: number;
    output_tokens?: number;
  };
  run_id: string;
  items: I[];
  evidence: SourceRef[];
  warnings: string[];
  policy_sources?: string[];
  metrics?: M;
  quarter?: string;
}
type ClaimsResult = ReviewResult<ClaimItem>;
type InventoryResult = ReviewResult<InventoryItem, InventoryMetrics>;
type SchemeResult = ReviewResult<SchemeItem, SchemeMetrics>;
interface ReviewRequest {
  task: Task;
  use_model?: boolean;
  reference?: string;
  text?: string;
  stockist_code?: string;
  received_date?: string;
  status_only?: boolean;
  cnf_code?: string;
  snapshot_date?: string;
  sku_code?: string;
  donor_keep_months?: number;
  quarter?: string;
}
interface EmailRecord {
  email_id: string;
  from_name: string;
  subject: string;
  received_date: string;
  stockist_code_by_mailbox_rule: string;
  body: string;
}
interface Catalog {
  emails: EmailRecord[];
  locations: [string, string][];
  snapshots: string[];
  skus: { code: string; name: string }[];
  quarters: string[];
}
interface QuarterMetrics {
  quarter: string;
  sales_inr: number;
  fill_pct: number;
  expiry_claims_inr: number;
  free_goods_pct: number;
}
interface Overview {
  source_version: string;
  quarters: QuarterMetrics[];
  quality: Record<
    string,
    { raw: number; retained: number; removed_exact_duplicates: number }
  >;
}
interface ReviewRecord {
  reviewer: string;
  disposition: string;
  note: string;
  reviewed_at: string;
  result: ReviewResult;
}
interface BatchResult {
  results: ClaimsResult[];
}
interface ValidationReport {
  passed: number;
  total: number;
  scope: string;
  results: { case: string; expected: string; passed: boolean }[];
}
interface SourceRecord {
  file: string;
  row: number;
  record: Record<string, unknown>;
  row_convention: string;
}
interface AppState {
  catalog: Catalog | null;
  results: Partial<Record<ReviewKey, ReviewResult>>;
  batch: ClaimsResult[];
  history: ReviewRecord[];
  active: TabName;
  busy: boolean;
}
interface DOMElements {
  "email-select": HTMLSelectElement;
  "claim-mode": HTMLSelectElement;
  reference: HTMLInputElement;
  "status-only": HTMLInputElement;
  received: HTMLInputElement;
  "email-text": HTMLTextAreaElement;
  stockist: HTMLInputElement;
  "use-model": HTMLInputElement;
  "batch-refs": HTMLTextAreaElement;
  location: HTMLSelectElement;
  snapshot: HTMLSelectElement;
  sku: HTMLSelectElement;
  retention: HTMLInputElement;
  quarter: HTMLSelectElement;
  "source-dialog": HTMLDialogElement;
  "claims-form": HTMLFormElement;
  "inventory-form": HTMLFormElement;
  "schemes-form": HTMLFormElement;
  "run-batch": HTMLButtonElement;
  "run-validation": HTMLButtonElement;
}
