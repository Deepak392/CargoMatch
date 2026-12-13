// Pure presentation helpers (unit-tested in tests/format.test.ts).

export const STALE_DAYS = 180;

/** "SHOCK_PROTECTION" -> "Shock protection" */
export function codeLabel(code: string | null | undefined): string {
  if (!code) return "—";
  const s = code.replace(/_/g, " ").toLowerCase();
  return s.charAt(0).toUpperCase() + s.slice(1);
}

const REASONS: Record<string, string> = {
  INTERCITY_CARGO_UNDOCUMENTED: "Route is advertised; coverage for this cargo is not documented",
  INTERCITY_ROUTE_UNDOCUMENTED: "Intercity route is not documented",
  AREA_NOT_SERVED: "Does not serve the pickup or delivery area",
  AREA_UNDOCUMENTED: "Service area not documented",
  AREA_PARTIALLY_DOCUMENTED: "Coverage for one of the shipment addresses is not documented",
  AREA_STALE: "Service-area information is older than 180 days",
  CARGO_UNSUPPORTED: "Does not carry this cargo type",
  CARGO_UNDOCUMENTED: "Cargo type support not documented",
  CARGO_STALE: "Cargo support information is older than 180 days",
  CARGO_CONFLICT: "Sources disagree on cargo support",
  CAPABILITY_MISSING: "Recorded as not offering",
  CAPABILITY_UNDOCUMENTED: "No evidence of",
  CAPABILITY_STALE: "Evidence older than 180 days for",
  CAPABILITY_CONFLICT: "Sources disagree on",
  ENCLOSED_VEHICLE_UNAVAILABLE: "No enclosed vehicle large enough",
  VEHICLE_TOO_SMALL: "No vehicle large enough for the load",
  VEHICLE_UNDOCUMENTED: "No vehicles documented",
  VEHICLE_SPEC_UNKNOWN: "Vehicle size or payload not documented",
  PROVIDER_INACTIVE: "Provider is inactive",
  PROVIDER_PENDING_REVIEW: "Provider record awaiting review",
};

/** "CAPABILITY_UNDOCUMENTED:SHOCK_PROTECTION" -> "No evidence of shock protection" */
export function reasonLabel(reason: string): string {
  const [code, arg] = reason.split(":");
  const base = REASONS[code] ?? codeLabel(code);
  return arg ? `${base} ${codeLabel(arg).toLowerCase()}` : base;
}

const FACTORS: Record<string, string> = {
  capability_fit: "Handling capabilities", vehicle_suitability: "Vehicle suitability", geographic_fit: "Area coverage",
  cargo_compatibility: "Cargo experience", graph_corroboration: "Document corroboration",
};
export const factorLabel = (k: string) => FACTORS[k] ?? codeLabel(k);

/** Whole days between an ISO timestamp and `now`; null if missing/invalid. */
export function ageDays(iso: string | null | undefined, now: Date = new Date()): number | null {
  if (!iso) return null;
  const t = Date.parse(iso);
  if (Number.isNaN(t)) return null;
  return Math.max(0, Math.floor((now.getTime() - t) / 86_400_000));
}

export type Freshness = {label: string; stale: boolean};
export function freshness(iso: string | null | undefined, now: Date = new Date()): Freshness {
  const d = ageDays(iso, now);
  if (d === null) return {label: "date unknown", stale: true};
  const label = d === 0 ? "today" : d === 1 ? "1 day ago" : d < 60 ? `${d} days ago` : `${Math.round(d / 30)} months ago`;
  return {label, stale: d > STALE_DAYS};
}

export function formatDate(iso: string | null | undefined): string {
  if (!iso) return "—";
  const t = new Date(iso);
  return Number.isNaN(t.getTime()) ? "—" : t.toLocaleDateString("en-IN", {day: "numeric", month: "short", year: "numeric"});
}

/** Parses ?p=A,B,C into 2–3 unique provider ids (anything else returns []). */
export function parseCompareIds(raw: string | null): string[] {
  const ids = [...new Set((raw ?? "").split(",").map(s => s.trim()).filter(s => /^PRV-[A-Z]-\d{4}$/.test(s)))];
  return ids.length >= 2 && ids.length <= 3 ? ids : [];
}

/** Toggle an id in a selection capped at `max`; returns the same array when the cap blocks an add. */
export function toggleSelection(sel: string[], id: string, max = 3): string[] {
  if (sel.includes(id)) return sel.filter(x => x !== id);
  return sel.length >= max ? sel : [...sel, id];
}

export const pct = (v: number | null | undefined) => (v === null || v === undefined ? "n/a" : `${Math.round(v * 100)}%`);

/** Splits claims by provider while keeping each claim's order. */
export function claimsByProvider<T extends {provider_id: string}>(claims: T[]): Record<string, T[]> {
  return claims.reduce<Record<string, T[]>>((acc, c) => { (acc[c.provider_id] ||= []).push(c); return acc; }, {});
}

export const STATUS_STEPS = ["SUBMITTED", "UNDER_REVIEW", "PROVIDER_ACCEPTED", "BOOKING_CONFIRMED"] as const;
