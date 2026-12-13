"use client";
import Link from "next/link";
import {ApiError} from "../lib/api/client";
import {freshness, type Freshness} from "../lib/format";

export const btnPrimary = "cm-button cm-button-primary";
export const btnGhost = "cm-button cm-button-secondary";
export const input = "cm-input";

export function Card({children, className = ""}: {children: React.ReactNode; className?: string}) {
  return <section className={`cm-card ${className}`}>{children}</section>;
}

export type Tone = "green" | "amber" | "red" | "slate" | "violet" | "teal";
export function Badge({tone = "slate", children, title}: {tone?: Tone; children: React.ReactNode; title?: string}) {
  return <span title={title} className="cm-badge" data-tone={tone}>{children}</span>;
}

/** FR-UI-07: makes the provenance of every record visible. */
export function DataStatusBadge({status}: {status: string | null | undefined}) {
  if (status === "provider_supplied") return <Badge tone="green">Provider supplied</Badge>;
  if (status === "source_listed") return <Badge tone="teal">Website-listed</Badge>;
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
  return <div role="status" className="flex items-center gap-3 py-10 text-slate-600"><span className="cm-spinner h-5 w-5 animate-spin rounded-full border-2 border-brand border-t-transparent" />{label}</div>;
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
  return <div role="alert" data-testid="error" className="cm-notice" data-tone="red">
    <p className="font-semibold">{e.message}</p>
    {HINTS[e.code] && <p className="mt-1 text-sm">{HINTS[e.code]}</p>}
    <p className="mt-1 text-xs opacity-70">Code: {e.code}</p>
    <div className="mt-3 flex gap-2">{retry && <button className={btnGhost} onClick={retry}>Try again</button>}<Link className={btnGhost} href="/ship">New search</Link></div>
  </div>;
}

export function Empty({title, children}: {title: string; children?: React.ReactNode}) {
  return <div className="rounded-xl border border-dashed border-slate-300 bg-white p-6 text-center"><p className="font-semibold">{title}</p>{children && <div className="mt-2 text-sm text-slate-600">{children}</div>}</div>;
}
