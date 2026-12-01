"use client";
import Link from "next/link";
import {ApiError} from "../lib/api/client";
import {freshness, type Freshness} from "../lib/format";

export const btn = "inline-flex items-center justify-center gap-2 rounded-lg px-4 py-2.5 font-medium transition disabled:opacity-50 disabled:cursor-not-allowed";
export const btnPrimary = `${btn} bg-brand text-white hover:bg-teal-800`;
export const btnGhost = `${btn} border border-slate-300 bg-white hover:bg-slate-50`;
export const input = "w-full rounded-lg border border-slate-300 bg-white px-3 py-2 focus:outline-none focus:ring-2 focus:ring-brand";

export function Card({children, className = ""}: {children: React.ReactNode; className?: string}) {
  return <section className={`rounded-2xl border border-slate-200 bg-white p-5 shadow-sm ${className}`}>{children}</section>;
}

const TONES = {
  green: "bg-emerald-50 text-emerald-800 ring-emerald-200", amber: "bg-amber-50 text-amber-900 ring-amber-200",
  red: "bg-rose-50 text-rose-800 ring-rose-200", slate: "bg-slate-100 text-slate-700 ring-slate-200",
  violet: "bg-violet-50 text-violet-800 ring-violet-200", teal: "bg-teal-50 text-teal-800 ring-teal-200",
} as const;
export type Tone = keyof typeof TONES;
export function Badge({tone = "slate", children, title}: {tone?: Tone; children: React.ReactNode; title?: string}) {
  return <span title={title} className={`inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium ring-1 ring-inset ${TONES[tone]}`}>{children}</span>;
}

/** FR-UI-07: makes the provenance of every record visible. */
export function DataStatusBadge({status}: {status: string | null | undefined}) {
  if (status === "synthetic") return <Badge tone="violet" title="Fictional record created for testing">Synthetic</Badge>;
  if (status === "verified") return <Badge tone="green">Verified</Badge>;
  if (status === "unverified" || status === "self_reported") return <Badge tone="amber">Unverified</Badge>;
  return <Badge>{status ?? "unknown"}</Badge>;
}

export function TriBadge({value}: {value: string}) {
  return value === "yes" ? <Badge tone="green">Yes</Badge> : value === "no" ? <Badge tone="red">No</Badge> : <Badge tone="amber">Unknown</Badge>;
}

export function FreshnessBadge({iso, f = freshness(iso)}: {iso: string | null | undefined; f?: Freshness}) {
  return <Badge tone={f.stale ? "amber" : "slate"} title={iso ?? undefined}>{f.stale ? "Stale · " : ""}{f.label}</Badge>;
}

export function Loading({label = "Loading…"}: {label?: string}) {
  return <div role="status" className="flex items-center gap-3 py-10 text-slate-600"><span className="h-5 w-5 animate-spin rounded-full border-2 border-brand border-t-transparent" />{label}</div>;
}

const HINTS: Record<string, string> = {
  API_UNREACHABLE: "Start the services with `docker compose up -d` and try again.",
  RUN_NOT_FOUND: "The search may have been made on another database. Start a new search.",
  SHIPMENT_NOT_FOUND: "Start a new search.",
  REQUEST_NOT_FOUND: "Check the reference (format CM-XXXXXXXX).",
};
/** FR-UI-06: dependency / validation / not-found states with a next step. */
export function ErrorView({error, retry}: {error: unknown; retry?: () => void}) {
  const e = error instanceof ApiError ? error : new ApiError(0, "UNEXPECTED", "Something went wrong.");
  return <div role="alert" data-testid="error" className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-rose-900">
    <p className="font-semibold">{e.message}</p>
    {HINTS[e.code] && <p className="mt-1 text-sm">{HINTS[e.code]}</p>}
    <p className="mt-1 text-xs opacity-70">Code: {e.code}</p>
    <div className="mt-3 flex gap-2">{retry && <button className={btnGhost} onClick={retry}>Try again</button>}<Link className={btnGhost} href="/ship">New search</Link></div>
  </div>;
}

export function Empty({title, children}: {title: string; children?: React.ReactNode}) {
  return <div className="rounded-xl border border-dashed border-slate-300 bg-white p-6 text-center"><p className="font-semibold">{title}</p>{children && <div className="mt-2 text-sm text-slate-600">{children}</div>}</div>;
}

export function SyntheticBanner() {
  return <p className="rounded-lg bg-violet-50 px-3 py-2 text-sm text-violet-900 ring-1 ring-violet-200">
    Demo data: providers marked <strong>Synthetic</strong> are fictional and created for testing. Nothing is sent to them.</p>;
}
