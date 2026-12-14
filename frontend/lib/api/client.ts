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

async function call<T>(path: string, init?: RequestInit & {timeoutMs?: number; sameOrigin?: boolean}, accepts?: (status: number, body: unknown) => boolean): Promise<T> {
  let res: Response;
  try {
    res = await fetch(apiUrl(init?.sameOrigin ? "" : BASE(), path), {cache: "no-store", ...init, headers: {"Content-Type": "application/json", ...(init?.headers || {})},
      signal: AbortSignal.timeout(init?.timeoutMs ?? 30000)});
  } catch { throw toApiError(0, null); }
  const body = await res.json().catch(() => null);
  if (!res.ok && !accepts?.(res.status, body)) throw toApiError(res.status, body);
  return body as T;
}
const post = <T,>(path: string, data: unknown, timeoutMs?: number, credentials?: RequestCredentials) =>
  call<T>(path, {method: "POST", body: JSON.stringify(data), timeoutMs, credentials});

export type TrackingDemoPlace = {id: string; name: string; city: string};
export type TrackingDemoEstimate = {
  pickup: {name: string; city: string; point: TrackingPoint};
  dropoff: {name: string; city: string; point: TrackingPoint};
  driver: {base: string; point: TrackingPoint; candidate_count: number};
  route: {approach: TrackingPoint[]; delivery: TrackingPoint[]};
  pickup_seconds: number; delivery_seconds: number; loading_minutes: number; delivery_meters: number;
  price: {base: number; distance: number; drive_time: number; protective_handling: number; total: number;
    per_km: number; per_driving_minute: number};
};
export const getTrackingDemoPlaces = () => call<TrackingDemoPlace[]>("api/v1/tracking-demo/places");
export const estimateTrackingDemo = (pickup_id: string, dropoff_id: string, handling: "standard" | "protective") =>
  post<TrackingDemoEstimate>("api/v1/tracking-demo/estimate", {pickup_id, dropoff_id, handling});

export function getPushSettings() {
  return call<{public_key: string | null; registered: string[]}>("/api/v1/dashboard/push", {credentials: "include"});
}

export function updatePushSubscription(action: "subscribe" | "unsubscribe" | "test", subscription: PushSubscription) {
  return post<void>(`/api/v1/dashboard/push/${action}`, action === "subscribe" ? subscription.toJSON() : {
    endpoint: subscription.endpoint,
  }, undefined, "include");
}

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
export type OtherEntry = {provider_id: string; name: string; data_status: string; checks: Check[]; reasons: string[];
  suggestion_rank?: number};
export type Run = {run_id: string; shipment_id: string; mode: string; created_at: string; strategy: string; config_version: string;
  as_of: string; degraded: string[]; counts: Record<string, number>; eligible: RankedEntry[]; unconfirmed: OtherEntry[];
  excluded: OtherEntry[]; empty_state: string | null; notes: string[]; intercity_route?: CityPair};
export type EvidenceItem = {id: string; provider_id: string; kind: "match" | "fact" | "passage"; text: string; stale: boolean;
  source_id?: string | null; data_status?: string | null; observed_at?: string | null; chunk_id?: string | null};
export type Claim = {provider_id: string; text: string; evidence_ids: string[]; kind: "supported" | "missing" | "stale" | "conflict"};
export type Explanation = {explanation_id: string; run_id: string; status: "grounded" | "partially_grounded" | "fallback"; label: string;
  mode: "explain" | "compare"; question: string | null; providers: {provider_id: string; rank: number | null}[];
  summary: string; claims: Claim[]; missing_information: string[]; evidence: EvidenceItem[];
  validation: {issues: {code: string}[]}; degraded: string[]; notes: string[]};
export type Fact = {source_id: string; data_status: string; observed_at: string | null};
export type City = {city_id: string; name: string};
export type CityPair = {origin_city_id: string; destination_city_id: string; origin_name: string; destination_name: string};
export type ProviderRoute = CityPair & {route_id: string; scope: string; cargo_code: string | null; source_title: string;
  source_url: string | null};
export type ProviderListing = {provider_id: string; name: string; description: string | null; base_locality_id: string | null;
  record_status: string; data_status: string; last_updated_at: string | null; routes: ProviderRoute[]};
export type Provider = ProviderListing & {source_id: string; last_verified_at: string | null; website: string | null;
  sources: {source_id: string; title: string; url: string | null}[];
  provider_cargo_support: (Fact & {cargo_code: string; supported: Tri; evidence_note: string | null})[];
  provider_capability: (Fact & {capability_code: string; available: Tri; valid_until: string | null})[];
  [k: string]: unknown};
export type PublicCitation = {id: string; source_id: string; source_title: string; source_url: string; observed_at: string; stale: boolean};
export type ProviderEvidence = {
  excerpts: (PublicCitation & {topic: "services" | "handling"; text: string})[];
  routes: (PublicCitation & {origin: string; destination: string; scope: string})[];
  route_count: number};
export type Locality = {locality_id: string; name: string; zone_id: string; city_id: string};
export type Code = {code: string; name?: string; label?: string; [k: string]: unknown};
export type RequestStatus = {reference: string; status: string; status_label: string; provider_id: string; provider_outcome: string;
  run_id: string; shipment_id: string; explanation_id: string | null; contact: Record<string, string> | null; created_at: string;
  history: {status: string; label: string; at: string; note: string | null; actor: string}[]; next_statuses: string[]; notes: string[];
  provider_reply?: ProviderReply | null; can_confirm_quote?: boolean; dispatch_progress?: "pickup" | "delivery" | "delivered" | null};
export type ProviderReply = {decision: "accept" | "decline"; note: string; quote_inr: number | null; available_from: string | null};
export type ProviderInvitation = {reference: string; provider: string; can_reply: boolean; response: ProviderReply | null; shipment: ShipmentFields};
export type AccountSession = {google_enabled: boolean; user: {name: string; email: string} | null};
export type DashboardActivity = {
  searches: {shipment_id: string; run_id: string | null; created_at: string; cargo: string | null;
    pickup: string | null; delivery: string | null}[];
  requests: {reference: string; status: string; status_label: string; updated_at: string; provider_name: string | null}[];
};
export type DispatchDriver = {driver_id: string; vehicle_id: string; name: string; opted_in: boolean; available: boolean;
  lat: number; lon: number; location_at: string; available_until: string; capabilities: string[]};
export type DispatchJob = {reference: string; pickup_lat: number; pickup_lon: number; delivery_lat: number; delivery_lon: number;
  pickup_from: string; pickup_by: string; delivery_from: string; delivery_by: string; loading_minutes: number; unloading_minutes: number};
type DispatchMatch = {reference: string; driver_id: string; driver_name: string; pickup_seconds: number; pickup_meters: number;
  pickup_at: string; delivery_at: string};
type DispatchTotals = {matches: number; pickup_seconds: number; empty_meters: number};
export type DispatchPreview = {suggestions: DispatchMatch[]; unmatched: {reference: string; reason: string}[];
  drivers_considered: number; jobs_considered: number; optimized: DispatchTotals; baseline: DispatchTotals};
export type DispatchDesk = {router_configured: boolean; intercity_enabled?: boolean; drivers: DispatchDriver[]; jobs: (DispatchJob & {request_status: string})[];
  checkins: {driver_id: string; name: string; expires_at: string}[];
  vehicles: {vehicle_id: string; provider_name: string; vehicle_category: string}[];
  offers: {offer_id: string; reference: string; driver_name: string; status: string; expires_at: string; note: string | null; picked_up_at: string | null;
    plan: Omit<DispatchMatch, "driver_name">}[]};

// ---------- endpoints ----------
export const getHealth = () => call<Health>("health", {timeoutMs: 20000}, (status, body) =>
  status === 503 && typeof body === "object" && body !== null && "status" in body && body.status === "degraded"
  && "dependencies" in body && typeof body.dependencies === "object" && body.dependencies !== null);
export const getReference = <T,>(kind: string) => call<T[]>(`api/v1/reference/${kind}`);
export const getAccountSession = () => call<AccountSession>("api/v1/auth/session", {credentials: "include"});
export const getDashboard = () => call<DashboardActivity>("api/v1/dashboard", {credentials: "include"});
export const googleSignInUrl = () => apiUrl(BASE(), "api/v1/auth/google/start");
export const signOut = () => call<void>("api/v1/auth/sign-out", {method: "POST", credentials: "include"});
export const ADMIN_SESSION_ENDED = "cargomatch:admin-session-ended";
export const getAdminSession = () => call<{authenticated: boolean}>("api/v1/admin/auth/session", {credentials: "include"});
export const adminSignIn = (token: string) => call<void>("api/v1/admin/auth/sign-in", {
  method: "POST", credentials: "include", headers: {Authorization: `Bearer ${token}`},
});
export const adminSignOut = () => call<void>("api/v1/admin/auth/sign-out", {method: "POST", credentials: "include"});
async function adminCall<T>(path: string, init?: RequestInit) {
  try {
    return await call<T>(path, {...init, credentials: "include"});
  } catch (error) {
    if (error instanceof ApiError && error.status === 401 && typeof window !== "undefined") {
      window.dispatchEvent(new Event(ADMIN_SESSION_ENDED));
    }
    throw error;
  }
}
export function dispatchCall<T>(action = "", data?: object) {
  return adminCall<T>(`api/v1/admin/dispatch${action}`, {
    ...(data ? {method: "POST", body: JSON.stringify(data)} : {})});
}
export type DriverCheckIn = {name: string; provider: string; expires_at: string; available_until: string | null;
  tracking_offer_id?: string | null; traffic_eta_available?: boolean;
  pending_offer?: {offer_id: string; reference: string; expires_at: string; plan: {pickup_at: string}} | null};
type TrackingPoint = {lat: number; lng: number};
export type ShipmentTracking = {stage: "unavailable" | "pickup" | "delivery" | "delivered"; driver?: TrackingPoint;
  pickup?: TrackingPoint; delivery?: TrackingPoint; location_at?: string; eta_seconds?: number | null; traffic_aware?: boolean};
export const getShipmentTracking = (ref: string) => call<ShipmentTracking>(
  `api/v1/requests/${encodeURIComponent(ref.trim())}/tracking`, {credentials: "include", timeoutMs: 8000});
export function driverCheckIn<T>(token: string, action = "", data?: object) {
  return call<T>(`api/v1/driver/check-in${action}`, {headers: {Authorization: `Bearer ${token}`},
    sameOrigin: typeof window !== "undefined" && window.location.protocol === "https:",
    ...(data ? {method: "POST", body: JSON.stringify(data)} : {})});
}
export const parseShipment = (text: string, fields: Partial<ShipmentFields> = {}) => post<ParseResult>("api/v1/shipments/parse", {text, fields: clean(fields)});
export const saveShipment = (text: string, fields: Partial<ShipmentFields> = {}) =>
  post<SavedShipment>("api/v1/shipments", {text, fields: clean(fields)}, undefined, "include");
export const recommend = (shipment_id: string) => post<Run>("api/v1/providers/recommendations", {shipment_id}, undefined, "include");
export const getRun = (runId: string) => call<Run>(`api/v1/recommendations/${encodeURIComponent(runId)}`, {credentials: "include"});
export const getShipment = (id: string) => call<SavedShipment>(`api/v1/shipments/${encodeURIComponent(id)}`, {credentials: "include"});
export const getProvider = (id: string) => call<Provider>(`api/v1/providers/${encodeURIComponent(id)}`);
export const getProviderEvidence = (id: string) =>
  post<ProviderEvidence>(`api/v1/providers/${encodeURIComponent(id)}/evidence`, {}, 30000);
export const providerRouteQuery = (origin: string, destination: string) => new URLSearchParams({origin, destination}).toString();
export const getProviders = (origin?: string, destination?: string) =>
  call<ProviderListing[]>(`api/v1/providers?limit=100${origin && destination ? `&${providerRouteQuery(origin, destination)}` : ""}`);
export const explain = (run_id: string, provider_ids: string[], mode: "explain" | "compare" = "explain", question?: string) =>
  post<Explanation>("api/v1/graphrag/explain", {run_id, provider_ids, mode, question: question || null}, 60000, "include");
export const createRequest = (body: {run_id: string; provider_id: string; explanation_id?: string | null; contact?: Record<string, string> | null;
  consent: boolean; note?: string | null; acknowledge_unconfirmed: boolean}) => post<RequestStatus>("api/v1/requests", body, undefined, "include");
export const getRequest = (ref: string) => call<RequestStatus>(`api/v1/requests/${encodeURIComponent(ref.trim())}`, {credentials: "include"});
export const confirmQuote = (ref: string) => post<RequestStatus>(
  "api/v1/requests/" + encodeURIComponent(ref) + "/confirm-quote", {}, undefined, "include");
export const getAdminRequest = (ref: string) =>
  adminCall<RequestStatus>(`api/v1/admin/requests/${encodeURIComponent(ref.trim())}`);
export type AdminRequestQueue = {items: {reference: string; status: string; status_label: string; provider_id: string;
  provider_name: string | null; updated_at: string}[]; next_offset: number | null};
export const getAdminRequestQueue = (status: string, offset: number) =>
  adminCall<AdminRequestQueue>("api/v1/admin/requests?" + new URLSearchParams({offset: String(offset), ...(status ? {status} : {})}));
export const inviteProvider = (reference: string) => adminCall<{token: string; expires_at: string}>(
  "api/v1/admin/requests/" + encodeURIComponent(reference) + "/provider-link", {method: "POST"});
export type CatalogueReview = {provider_id: string; name: string; description: string; record_status: string; data_status: string};
export const getCatalogueReview = () => adminCall<CatalogueReview[]>("api/v1/admin/catalogue");
export const saveCatalogueReview = (providerId: string, data: object) => adminCall<CatalogueReview[]>(
  "api/v1/admin/catalogue/" + encodeURIComponent(providerId), {method: "POST", body: JSON.stringify(data)});
export const addFleetVehicle = (providerId: string, data: object) => adminCall<{vehicle_id: string}>(
  "api/v1/admin/catalogue/" + encodeURIComponent(providerId) + "/vehicles", {method: "POST", body: JSON.stringify(data)});
export const addCatalogueSource = (providerId: string, data: object) => adminCall<{source_id: string}>(
  "api/v1/admin/catalogue/" + encodeURIComponent(providerId) + "/sources", {method: "POST", body: JSON.stringify(data)});
export const providerResponse = (token: string, reply?: ProviderReply) => call<ProviderInvitation | null>(
  "api/v1/provider-response", {headers: {Authorization: "Bearer " + token},
    ...(reply ? {method: "POST", body: JSON.stringify(reply)} : {})});
export const changeRequestStatus = (ref: string, status: string, note: string) =>
  adminCall<RequestStatus>(`api/v1/requests/${encodeURIComponent(ref)}/status`, {
    method: "POST", body: JSON.stringify({status, note: note.trim() || null}),
  });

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
