"use client";
import Link from "next/link";
import {useParams, useRouter} from "next/navigation";
import {useCallback, useEffect, useState} from "react";
import {getRun, getShipment, type OtherEntry, type RankedEntry, type Run, type SavedShipment} from "../../../lib/api/client";
import {codeLabel, reasonLabel, toggleSelection} from "../../../lib/format";
import {Badge, btnGhost, btnPrimary, Card, DataStatusBadge, Empty, ErrorView, Loading, SyntheticBanner} from "../../../components/ui";
import {CheckList, FactorBars} from "../../../components/Factors";
import ExplanationPanel from "../../../components/ExplanationPanel";

export default function Results() {
  const {runId} = useParams<{runId: string}>();
  const router = useRouter();
  const [run, setRun] = useState<Run | null>(null);
  const [ship, setShip] = useState<SavedShipment | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [selected, setSelected] = useState<string[]>([]);
  const load = useCallback(() => {
    setError(null);
    getRun(runId).then(r => { setRun(r); return getShipment(r.shipment_id); }).then(setShip).catch(setError);
  }, [runId]);
  useEffect(load, [load]);

  if (error) return <ErrorView error={error} retry={load} />;
  if (!run) return <Loading label="Loading results…" />;
  const s = ship?.result.shipment;
  const toggle = (id: string) => setSelected(sel => toggleSelection(sel, id));
  return <div className="space-y-6">
    <div className="flex flex-wrap items-start justify-between gap-4">
      <div><h1 className="text-3xl font-bold">Recommended providers</h1>
        {s && <p className="mt-1 text-slate-700">{s.quantity} × {codeLabel(s.cargo_category)}, {s.total_weight_kg} kg · {codeLabel(s.pickup_locality_id)} → {codeLabel(s.destination_locality_id)}
          {s.required_capabilities.length > 0 && <> · requires {s.required_capabilities.map(c => codeLabel(c).toLowerCase()).join(", ")}</>}</p>}
        <p className="mt-1 text-xs text-slate-500">Run {run.run_id.slice(0, 8)} · {run.strategy} · {run.config_version} · data as of {run.as_of}</p></div>
      <Link className={btnGhost} href="/ship">New search</Link>
    </div>
    {run.mode === "synthetic" && <SyntheticBanner />}
    {run.degraded.length > 0 && <p className="rounded-lg bg-amber-50 px-3 py-2 text-sm text-amber-900 ring-1 ring-amber-200">
      Reduced ranking: {run.degraded.map(codeLabel).join(", ")} unavailable for this search; its weight was shared across the other factors.</p>}

    <section aria-labelledby="eligible-h" className="space-y-4">
      <h2 id="eligible-h" className="text-xl font-bold">Eligible ({run.eligible.length})</h2>
      {run.eligible.length === 0 && <Empty title="No provider meets every hard requirement.">{run.empty_state}</Empty>}
      {run.eligible.map(e => <RankedCard key={e.provider_id} e={e} runId={run.run_id} selected={selected.includes(e.provider_id)} onToggle={() => toggle(e.provider_id)} canSelect={selected.length < 3} />)}
      <p className="text-xs text-slate-500">{run.notes.join(" ")}</p>
    </section>

    {run.unconfirmed.length > 0 && <section aria-labelledby="unc-h" className="space-y-3">
      <h2 id="unc-h" className="text-xl font-bold">Unconfirmed ({run.unconfirmed.length})</h2>
      <p className="text-sm text-slate-600">These providers might suit you, but at least one requirement is not documented. They are not ranked.</p>
      <div className="grid gap-3 md:grid-cols-2">{run.unconfirmed.map(u => <OtherCard key={u.provider_id} u={u} runId={run.run_id} tone="amber" />)}</div>
    </section>}

    {run.excluded.length > 0 && <details className="rounded-xl border bg-white p-4">
      <summary className="cursor-pointer font-semibold">Excluded ({run.excluded.length}) — failed a hard requirement</summary>
      <div className="mt-3 grid gap-3 md:grid-cols-2">{run.excluded.map(u => <OtherCard key={u.provider_id} u={u} runId={run.run_id} tone="red" />)}</div>
    </details>}

    {selected.length > 0 && <div className="sticky bottom-4 flex items-center justify-between gap-3 rounded-xl bg-ink p-4 text-white shadow-lg">
      <span>{selected.length} selected {selected.length < 2 && "· pick at least 2 to compare"}</span>
      <span className="flex gap-2"><button className="rounded-lg px-3 py-2 ring-1 ring-white/40" onClick={() => setSelected([])}>Clear</button>
        <button className={btnPrimary} disabled={selected.length < 2} onClick={() => router.push(`/compare?run=${run.run_id}&p=${selected.join(",")}`)}>Compare</button></span>
    </div>}
  </div>;
}

function RankedCard({e, runId, selected, onToggle, canSelect}: {e: RankedEntry; runId: string; selected: boolean; onToggle: () => void; canSelect: boolean}) {
  return <Card className={selected ? "ring-2 ring-brand" : ""}>
    <div className="flex flex-wrap items-start justify-between gap-3" data-testid="ranked-provider">
      <div className="flex items-start gap-4">
        <span className="grid h-10 w-10 place-items-center rounded-full bg-ink text-lg font-bold text-white" aria-label={`Rank ${e.rank}`}>{e.rank}</span>
        <div><h3 className="text-lg font-bold">{e.name}</h3>
          <div className="mt-1 flex flex-wrap items-center gap-2 text-sm"><span className="text-slate-500">{e.provider_id}</span><DataStatusBadge status={e.data_status} />
            <Badge tone="teal" title="Relative to the other providers in this search">{e.band} · {e.score}</Badge></div></div>
      </div>
      <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={selected} disabled={!selected && !canSelect} onChange={onToggle} /> Compare</label>
    </div>
    <div className="mt-4 grid gap-6 md:grid-cols-2">
      <div><h4 className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">Match factors (system)</h4><FactorBars factors={e.factors} /></div>
      <div><h4 className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">Hard checks</h4><CheckList checks={e.checks} /></div>
    </div>
    <div className="mt-4 flex flex-wrap gap-2">
      <Link className={btnGhost} href={`/providers/${e.provider_id}?run=${runId}`}>Provider details</Link>
      <Link className={btnGhost} href={`/request?run=${runId}&provider=${e.provider_id}`}>Request contact</Link>
    </div>
    <div className="mt-4"><ExplanationPanel runId={runId} providerIds={[e.provider_id]} /></div>
  </Card>;
}

function OtherCard({u, runId, tone}: {u: OtherEntry; runId: string; tone: "amber" | "red"}) {
  return <div className="rounded-xl border bg-white p-4">
    <div className="flex items-center justify-between gap-2"><span className="font-semibold">{u.name}</span><DataStatusBadge status={u.data_status} /></div>
    <ul className="mt-2 space-y-1 text-sm">{u.reasons.map(r => <li key={r} className="flex gap-2"><Badge tone={tone}>{tone === "red" ? "No" : "?"}</Badge>{reasonLabel(r)}</li>)}</ul>
    <div className="mt-3 flex gap-3 text-sm">
      <Link className="text-brand underline" href={`/providers/${u.provider_id}?run=${runId}`}>Details</Link>
      {tone === "amber" && <Link className="text-brand underline" href={`/request?run=${runId}&provider=${u.provider_id}`}>Request contact anyway</Link>}
    </div>
  </div>;
}
