"use client";
import Link from "next/link";
import {useSearchParams} from "next/navigation";
import {Suspense, useCallback, useEffect, useState} from "react";
import {getRun, type Run} from "../../lib/api/client";
import {codeLabel, factorLabel, parseCompareIds, pct, reasonLabel} from "../../lib/format";
import {Badge, DataStatusBadge, Empty, ErrorView, Loading, TriBadge} from "../../components/ui";
import ExplanationPanel from "../../components/ExplanationPanel";

function Compare() {
  const params = useSearchParams();
  const runId = params.get("run") ?? "";
  const ids = parseCompareIds(params.get("p"));
  const [run, setRun] = useState<Run | null>(null);
  const [error, setError] = useState<unknown>(null);
  const load = useCallback(() => { if (runId) getRun(runId).then(setRun).catch(setError); }, [runId]);
  useEffect(load, [load]);
  if (!runId || ids.length === 0) return <Empty title="Choose 2 or 3 providers to compare from a results page." />;
  if (error) return <ErrorView error={error} retry={load} />;
  if (!run) return <Loading />;
  const comparable = [...run.eligible, ...run.unconfirmed.filter(e => e.suggestion_rank != null)];
  const entries = ids.flatMap(id => comparable.filter(e => e.provider_id === id));
  if (entries.length !== ids.length) return <Empty title="Choose eligible providers or potential matches from this search." />;
  const factorKeys = [...new Set(entries.flatMap(e => "factors" in e ? Object.keys(e.factors) : []))];
  const checkKeys = [...new Set(entries.flatMap(e => e.checks.map(c => c.check)))];
  return <div className="space-y-6">
    <Link href={`/results/${run.run_id}`} className="text-sm text-brand underline">← Back to results</Link>
    <h1 className="text-3xl font-bold">Compare providers</h1>
    <div className="cm-card cm-table-wrap cm-table-card" tabIndex={0} role="region" aria-label="Provider comparison table">
      <table className="cm-table cm-compare-table text-sm">
        <thead><tr className="bg-slate-50 text-left"><th className="p-3">Attribute</th>{entries.map(e => <th key={e.provider_id} className="p-3">
          <div className="font-bold">{e.name}</div><div className="mt-1 flex flex-wrap gap-1"><DataStatusBadge status={e.data_status} />
            {"rank" in e ? <Badge tone="teal">#{e.rank} · {e.band} · {e.score}</Badge>
              : <Badge tone="amber">Needs confirmation</Badge>}</div></th>)}</tr></thead>
        <tbody>
          {factorKeys.length > 0 && <tr><td colSpan={entries.length + 1} className="bg-slate-50 px-3 py-1 text-xs font-semibold uppercase text-slate-500">Match factors (system)</td></tr>}
          {factorKeys.map(k => <tr key={k} className="border-t"><td className="p-3">{factorLabel(k)}</td>{entries.map(e => <td key={e.provider_id} className="p-3 tabular-nums">{"factors" in e ? pct(e.factors[k]?.value) : "—"}</td>)}</tr>)}
          <tr><td colSpan={entries.length + 1} className="bg-slate-50 px-3 py-1 text-xs font-semibold uppercase text-slate-500">Hard checks</td></tr>
          {checkKeys.map(k => <tr key={k} className="border-t"><td className="p-3">{k.startsWith("capability:") ? codeLabel(k.split(":")[1]) : codeLabel(k)}</td>
            {entries.map(e => { const c = e.checks.find(x => x.check === k); return <td key={e.provider_id} className="p-3">{c ? <><TriBadge value={c.result} />{c.reason && <span className="ml-1 text-xs text-slate-500">{reasonLabel(c.reason)}</span>}</> : "—"}</td>; })}</tr>)}
        </tbody>
      </table>
    </div>
    <p className="text-xs text-slate-500">Order follows the ranking engine. The explanation below describes the evidence; it does not change the order.</p>
    <ExplanationPanel runId={run.run_id} providerIds={ids} mode="compare" />
  </div>;
}
export default function ComparePage() { return <Suspense fallback={<Loading />}><Compare /></Suspense>; }
