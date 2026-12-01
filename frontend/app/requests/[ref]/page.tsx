"use client";
import Link from "next/link";
import {useParams, useSearchParams} from "next/navigation";
import {Suspense, useCallback, useEffect, useState} from "react";
import {getRequest, type RequestStatus} from "../../../lib/api/client";
import {STATUS_STEPS} from "../../../lib/format";
import {Badge, btnGhost, Card, ErrorView, Loading} from "../../../components/ui";

function Status() {
  const {ref} = useParams<{ref: string}>();
  const isNew = useSearchParams().get("new") === "1";
  const [r, setR] = useState<RequestStatus | null>(null);
  const [error, setError] = useState<unknown>(null);
  const load = useCallback(() => { setError(null); getRequest(ref).then(setR).catch(setError); }, [ref]);
  useEffect(load, [load]);
  if (error) return <ErrorView error={error} retry={load} />;
  if (!r) return <Loading />;
  const reached = new Set(r.history.map(h => h.status));
  const terminal = r.status === "PROVIDER_DECLINED" || r.status === "CLOSED";
  return <div className="mx-auto max-w-2xl space-y-6">
    {isNew && <div role="status" className="rounded-xl bg-emerald-50 p-4 text-emerald-900 ring-1 ring-emerald-200">
      <p className="font-semibold">Request submitted.</p><p className="text-sm">Keep this reference to check progress: <span className="font-mono font-bold">{r.reference}</span></p></div>}
    <div className="flex items-center justify-between"><h1 className="text-3xl font-bold font-mono">{r.reference}</h1><Badge tone={terminal ? "slate" : "teal"}>{r.status_label}</Badge></div>
    <Card>
      <ol className="flex flex-wrap gap-2" aria-label="Progress">{STATUS_STEPS.map((s, i) => <li key={s} className="flex items-center gap-2 text-sm">
        <span className={`grid h-6 w-6 place-items-center rounded-full text-xs ${reached.has(s) ? "bg-brand text-white" : "bg-slate-200"}`}>{i + 1}</span>
        <span className={reached.has(s) ? "font-medium" : "text-slate-500"}>{r.history.find(h => h.status === s)?.label ?? s.replace(/_/g, " ").toLowerCase()}</span>
        {i < STATUS_STEPS.length - 1 && <span className="text-slate-300">→</span>}</li>)}</ol>
      {terminal && <p className="mt-3 text-sm text-slate-700">This request is {r.status_label.toLowerCase()}.</p>}
    </Card>
    <Card><h2 className="font-bold">History</h2>
      <ul className="mt-3 space-y-3">{[...r.history].reverse().map((h, i) => <li key={i} className="border-l-2 border-brand pl-3 text-sm">
        <p className="font-medium">{h.label}</p><p className="text-xs text-slate-500">{new Date(h.at).toLocaleString("en-IN")} · {h.actor}</p>
        {h.note && <p className="mt-1">{h.note}</p>}</li>)}</ul></Card>
    <Card><dl className="grid grid-cols-[8rem_1fr] gap-y-1 text-sm">
      <dt className="text-slate-500">Provider</dt><dd>{r.provider_id} {r.provider_outcome === "unconfirmed" && <Badge tone="amber">Unconfirmed</Badge>}</dd>
      <dt className="text-slate-500">Contact</dt><dd>{r.contact ? Object.values(r.contact).join(" · ") : "none given"}</dd>
    </dl><p className="mt-3 text-xs text-slate-500">{r.notes.join(" ")}</p></Card>
    <div className="flex gap-2"><button className={btnGhost} onClick={load}>Refresh</button><Link className={btnGhost} href={`/results/${r.run_id}`}>Back to results</Link></div>
  </div>;
}
export default function StatusPage() { return <Suspense fallback={<Loading />}><Status /></Suspense>; }
