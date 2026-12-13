"use client";
import {useState} from "react";
import {explain, type Claim, type EvidenceItem, type Explanation} from "../lib/api/client";
import {claimsByProvider} from "../lib/format";
import {Badge, btnGhost, btnPrimary, DataStatusBadge, ErrorView, input, Loading, type Tone} from "./ui";

const KIND: Record<Claim["kind"], {tone: Tone; label: string}> = {
  supported: {tone: "green", label: "Supported"}, missing: {tone: "amber", label: "Missing"},
  stale: {tone: "amber", label: "Stale"}, conflict: {tone: "red", label: "Conflict"},
};

/** Fetches and shows a GraphRAG explanation. AI text is visually separated from evidence and system factors. */
export default function ExplanationPanel({runId, providerIds, mode = "explain", onLoaded}: {
  runId: string; providerIds: string[]; mode?: "explain" | "compare"; onLoaded?: (e: Explanation) => void}) {
  const [data, setData] = useState<Explanation | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const [question, setQuestion] = useState("");
  const [open, setOpen] = useState<string | null>(null);

  async function load(q?: string) {
    setBusy(true); setError(null);
    try { const e = await explain(runId, providerIds, mode, q); setData(e); onLoaded?.(e); }
    catch (e) { setError(e); } finally { setBusy(false); }
  }
  if (!data && !busy && !error) return <button className={btnGhost} onClick={() => load()}>{mode === "compare" ? "Explain the differences" : "Why this provider?"}</button>;
  if (busy && !data) return <Loading label="Gathering evidence and checking the explanation…" />;
  if (error && !data) return <ErrorView error={error} retry={() => load()} />;
  if (!data) return null;

  const evidence = Object.fromEntries(data.evidence.map(i => [i.id, i]));
  const grouped = claimsByProvider(data.claims);
  const ai = data.status !== "fallback";
  return <div className="evidence-panel" data-testid="explanation">
    <div className="flex flex-wrap items-center gap-2">
      <Badge tone={ai ? "teal" : "slate"}>{data.label}</Badge>
      {data.status === "partially_grounded" && <Badge tone="amber" title="Some generated statements were removed because the evidence did not support them">Some statements removed</Badge>}
    </div>
    {data.summary.replace(/\.$/, "") !== data.label && <p className="mt-3">{data.summary}</p>}
    {data.question && <p className="mt-2 text-sm text-slate-600">{ai
      ? <>Question: “{data.question}”</>
      : "We couldn’t answer that follow-up right now. The shipment evidence is below."}</p>}
    {!ai && <button type="button" className={`${btnGhost} mt-3`} disabled={busy}
      onClick={() => load(data.question ?? undefined)}>{busy ? "Retrying…" : "Retry explanation"}</button>}
    {data.providers.map(p => <div key={p.provider_id} className="mt-4">
      {data.providers.length > 1 && <h4 className="font-semibold">{p.provider_id}{p.rank ? ` · rank ${p.rank}` : ""}</h4>}
      <ul className="mt-2 space-y-2">{(grouped[p.provider_id] ?? []).map((c, i) => <li key={i} className="rounded-lg bg-white p-3 text-sm ring-1 ring-slate-200">
        <div className="flex items-start justify-between gap-3"><span>{c.text}</span><Badge tone={KIND[c.kind].tone}>{KIND[c.kind].label}</Badge></div>
        {c.evidence_ids.length > 0 && <div className="mt-2 flex flex-wrap gap-1">{c.evidence_ids.map(id =>
          <button key={id} onClick={() => setOpen(open === id ? null : id)} aria-expanded={open === id}
            className="evidence-chip">{id}</button>)}</div>}
        {c.evidence_ids.includes(open ?? "") && evidence[open!] && <EvidenceView item={evidence[open!]} />}
      </li>)}</ul>
    </div>)}
    {data.missing_information.length > 0 && <div className="mt-4"><h4 className="text-sm font-semibold">Not documented</h4>
      <ul className="list-disc pl-5 text-sm text-slate-700">{data.missing_information.map(m => <li key={m}>{m}</li>)}</ul></div>}
    <p className="mt-4 text-xs text-slate-500">{data.notes.join(" ")}</p>
    <form className="mt-4 flex flex-col gap-2 sm:flex-row" onSubmit={e => { e.preventDefault(); if (!busy && question.trim()) load(question.trim()); }}>
      <input className={input} maxLength={500} placeholder="Ask about the evidence, e.g. “Is anti-static packing documented?”" value={question} onChange={e => setQuestion(e.target.value)} aria-label="Follow-up question" />
      <button className={btnPrimary} disabled={busy || !question.trim()}>{busy ? "…" : "Ask"}</button>
    </form>
    {error ? <div className="mt-3"><ErrorView error={error} /></div> : null}
  </div>;
}

function EvidenceView({item}: {item: EvidenceItem}) {
  return <div className="mt-2 rounded border-l-4 border-brand bg-slate-50 p-2 text-xs">
    <div className="mb-1 flex flex-wrap items-center gap-1 text-slate-600">
      <span className="font-semibold uppercase">{item.kind === "match" ? "System result" : item.kind === "fact" ? "Provider fact" : "Document passage"}</span>
      {item.data_status && <DataStatusBadge status={item.data_status} />}
      {item.source_id && <span>source {item.source_id}</span>}
      {item.observed_at && <span>· observed {item.observed_at}</span>}
      {item.stale && <Badge tone="amber">Older than 180 days</Badge>}
    </div>
    <p className="whitespace-pre-line">{item.text}</p>
  </div>;
}
