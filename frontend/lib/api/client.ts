// Typed client for the CargoMatch API. All calls go from the browser to NEXT_PUBLIC_API_URL.
export const apiUrl = (base: string, path: string) => `${base.replace(/\/$/, "")}/${path.replace(/^\//, "")}`;
const BASE = () => process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export class ApiError extends Error {
  constructor(public status: number, public code: string, message: string, public details?: unknown[]) { super(message); }
}

/** Turns the API error envelope {error:{code,message,details}} (or a 422 validation body) into an ApiError. */
export function toApiError(status: number, body: unknown): ApiError {
  const b = body as {error?: {code?: string; message?: string; details?: unknown[]}; detail?: unknown} | null;
  if (b?.error?.code) return new ApiError(status, b.error.code, b.error.message || b.error.code, b.error.details);
  if (status === 0) return new ApiError(0, "API_UNREACHABLE", "The CargoMatch API could not be reached. Is Docker running?");
  return new ApiError(status, status === 422 ? "VALIDATION_ERROR" : `HTTP_${status}`, status === 422 ? "Some fields are invalid." : "Unexpected server response.");
}

async function call<T>(path: string, init?: RequestInit & {timeoutMs?: number}): Promise<T> {
  let res: Response;
  try {
    res = await fetch(apiUrl(BASE(), path), {cache: "no-store", ...init, headers: {"Content-Type": "application/json", ...(init?.headers || {})},
      signal: AbortSignal.timeout(init?.timeoutMs ?? 30000)});
  } catch { throw toApiError(0, null); }
  const body = await res.json().catch(() => null);
  if (!res.ok) throw toApiError(res.status, body);
  return body as T;
}
const post = <T,>(path: string, data: unknown, timeoutMs?: number) => call<T>(path, {method: "POST", body: JSON.stringify(data), timeoutMs});

// ---------- types (mirror backend responses; only fields the UI uses) ----------
export type Health = {status: "ok" | "degraded"; dependencies: Record<string, string>};
export type Tri = "yes" | "no" | "unknown";
export type ShipmentFields = {
  cargo_category: string | null; quantity: number | null; unit_weight_kg: number | null; total_weight_kg: number | null;
  dimensions_cm: [number, number, number] | null; pickup_locality_id: string | null; destination_locality_id: string | null;
  fragility: "fragile" | "non_fragile" | null; declared_value_band: "low" | "medium" | "high" | null; declared_value_inr: number | null;
  time_window_text: string | null; required_capabilities: string[]; preferred_capabilities: string[];
};
export type ParseResult = {
  intent: string; status: "validated" | "clarification_required" | "out_of_scope" | string; shipment: ShipmentFields;
  clarifications: string[]; warnings: string[]; out_of_scope_codes: string[];
  guidance: {cargo_code: string; capability_code: string; source_id: string}[]; parser_version: string;
};
export type SavedShipment = {shipment_id: string; created_at: string; result: ParseResult};
export type Check = {check: string; result: Tri; reason: string | null; fact_refs: string[]};
export type Factor = {value: number | null; weight: number; contribution: number; detail: Record<string, unknown>};
export type RankedEntry = {rank: number; provider_id: string; name: string; data_status: string; score: number; band: string;
  checks: Check[]; factors: Record<string, Factor>};
export type OtherEntry = {provider_id: string; name: string; data_status: string; checks: Check[]; reasons: string[]};
export type Run = {run_id: string; shipment_id: string; mode: string; created_at: string; strategy: string; config_version: string;
  as_of: string; degraded: string[]; counts: Record<string, number>; eligible: RankedEntry[]; unconfirmed: OtherEntry[];
  excluded: OtherEntry[]; empty_state: string | null; notes: string[]};
export type EvidenceItem = {id: string; provider_id: string; kind: "match" | "fact" | "passage"; text: string; stale: boolean;
  source_id?: string | null; data_status?: string | null; observed_at?: string | null; chunk_id?: string | null};
export type Claim = {provider_id: string; text: string; evidence_ids: string[]; kind: "supported" | "missing" | "stale" | "conflict"};
export type Explanation = {explanation_id: string; run_id: string; status: "grounded" | "partially_grounded" | "fallback"; label: string;
  mode: "explain" | "compare"; question: string | null; model: string | null; providers: {provider_id: string; rank: number | null}[];
  summary: string; claims: Claim[]; missing_information: string[]; evidence: EvidenceItem[];
  validation: {issues: {code: string}[]}; degraded: string[]; notes: string[]};
export type Fact = {source_id: string; data_status: string; observed_at: string | null};
export type Provider = {provider_id: string; name: string; description: string | null; base_locality_id: string | null;
  record_status: string; data_status: string; source_id: string; last_updated_at: string | null; last_verified_at: string | null;
  provider_cargo_support: (Fact & {cargo_code: string; supported: Tri; evidence_note: string | null})[];
  provider_capability: (Fact & {capability_code: string; available: Tri; valid_until: string | null})[];
  [k: string]: unknown};
export type Locality = {locality_id: string; name: string; zone_id: string};
export type Code = {code: string; name?: string; label?: string; [k: string]: unknown};
export type RequestStatus = {reference: string; status: string; status_label: string; provider_id: string; provider_outcome: string;
  run_id: string; shipment_id: string; explanation_id: string | null; contact: Record<string, string> | null; created_at: string;
  history: {status: string; label: string; at: string; note: string | null; actor: string}[]; next_statuses: string[]; notes: string[]};

// ---------- endpoints ----------
export const getHealth = async (): Promise<Health> => {
  try { return await call<Health>("health", {timeoutMs: 20000}); }
  catch (e) { if (e instanceof ApiError && e.status === 503) throw e; throw e; }
};
export const getReference = <T,>(kind: string) => call<T[]>(`api/v1/reference/${kind}`);
export const parseShipment = (text: string, fields: Partial<ShipmentFields> = {}) => post<ParseResult>("api/v1/shipments/parse", {text, fields: clean(fields)});
export const saveShipment = (text: string, fields: Partial<ShipmentFields> = {}) => post<SavedShipment>("api/v1/shipments", {text, fields: clean(fields)});
export const recommend = (shipment_id: string, mode: "synthetic" | "real") => post<Run>("api/v1/providers/recommendations", {shipment_id, mode});
export const getRun = (runId: string) => call<Run>(`api/v1/recommendations/${encodeURIComponent(runId)}`);
export const getShipment = (id: string) => call<SavedShipment>(`api/v1/shipments/${encodeURIComponent(id)}`);
export const getProvider = (id: string) => call<Provider>(`api/v1/providers/${encodeURIComponent(id)}`);
export const explain = (run_id: string, provider_ids: string[], mode: "explain" | "compare" = "explain", question?: string) =>
  post<Explanation>("api/v1/graphrag/explain", {run_id, provider_ids, mode, question: question || null}, 60000);
export const createRequest = (body: {run_id: string; provider_id: string; explanation_id?: string | null; contact?: Record<string, string> | null;
  consent: boolean; note?: string | null; acknowledge_unconfirmed: boolean}) => post<RequestStatus>("api/v1/requests", body);
export const getRequest = (ref: string) => call<RequestStatus>(`api/v1/requests/${encodeURIComponent(ref.trim())}`);

/** Drops empty values so the parser only receives fields the user actually set (text extraction fills the rest). */
export function clean(fields: Partial<ShipmentFields>): Partial<ShipmentFields> {
  const out: Record<string, unknown> = {};
  for (const [k, v] of Object.entries(fields)) {
    if (v === null || v === undefined || v === "" || (Array.isArray(v) && v.length === 0)) continue;
    if (typeof v === "number" && !Number.isFinite(v)) continue;
    out[k] = v;
  }
  return out as Partial<ShipmentFields>;
}
