"use client";
import Link from "next/link";
import {useParams, useSearchParams} from "next/navigation";
import {Suspense, useCallback, useEffect, useState} from "react";
import {getProvider, type Provider} from "../../../lib/api/client";
import {codeLabel, formatDate} from "../../../lib/format";
import {Card, DataStatusBadge, ErrorView, FreshnessBadge, Loading, SyntheticBanner, TriBadge} from "../../../components/ui";

type Row = Record<string, unknown> & {source_id?: string; data_status?: string; observed_at?: string | null};

function Detail() {
  const {id} = useParams<{id: string}>();
  const run = useSearchParams().get("run");
  const [p, setP] = useState<Provider | null>(null);
  const [error, setError] = useState<unknown>(null);
  const load = useCallback(() => { setError(null); getProvider(id).then(setP).catch(setError); }, [id]);
  useEffect(load, [load]);
  if (error) return <ErrorView error={error} retry={load} />;
  if (!p) return <Loading />;
  const areas = (p.provider_service_area ?? []) as Row[];
  const vehicles = (p.vehicle ?? []) as Row[];
  const docs = (p.service_document ?? []) as Row[];
  return <div className="space-y-6">
    {run && <Link href={`/results/${run}`} className="text-sm text-brand underline">← Back to results</Link>}
    <div><h1 className="text-3xl font-bold">{p.name}</h1>
      <div className="mt-2 flex flex-wrap items-center gap-2 text-sm"><span className="text-slate-500">{p.provider_id}</span><DataStatusBadge status={p.data_status} />
        <span>Base: {codeLabel(p.base_locality_id)}</span><span>· updated {formatDate(p.last_updated_at)}</span>
        <span>· {p.last_verified_at ? `verified ${formatDate(p.last_verified_at)}` : "not independently verified"}</span></div>
      {p.description && <p className="mt-3 text-slate-700">{p.description}</p>}</div>
    {p.data_status === "synthetic" && <SyntheticBanner />}
    <p className="text-sm text-slate-600">Every fact shows its source and age. “Unknown” means no evidence either way. Facts older than 180 days are treated as unknown when ranking.</p>
    <div className="grid gap-6 lg:grid-cols-2">
      <FactTable title="Handling capabilities" rows={p.provider_capability as unknown as Row[]} label={r => codeLabel(r.capability_code as string)} value={r => <TriBadge value={r.available as string} />} />
      <FactTable title="Cargo types" rows={p.provider_cargo_support as unknown as Row[]} label={r => codeLabel(r.cargo_code as string)} value={r => <TriBadge value={r.supported as string} />} />
      <FactTable title="Service area" rows={areas} label={r => `${codeLabel(r.area_type as string)}: ${codeLabel(r.area_id as string)}`} value={() => null} />
      <FactTable title="Vehicles" rows={vehicles} label={r => `${codeLabel(r.vehicle_category as string)} (${r.vehicle_id})`}
        value={r => <span className="text-xs text-slate-600">{r.payload_kg ? `${r.payload_kg} kg` : "payload ?"} · enclosed {String(r.enclosed ?? "?")}</span>} />
    </div>
    {docs.length > 0 && <Card><h2 className="font-bold">Service documents</h2>
      {docs.map(d => <details key={d.document_id as string} className="mt-3"><summary className="cursor-pointer font-medium">{d.title as string}
        <span className="ml-2 inline-flex gap-1 align-middle"><DataStatusBadge status={d.data_status} /></span></summary>
        <p className="mt-2 whitespace-pre-line text-sm text-slate-700">{d.text as string}</p></details>)}</Card>}
  </div>;
}

function FactTable({title, rows, label, value}: {title: string; rows: Row[]; label: (r: Row) => string; value: (r: Row) => React.ReactNode}) {
  return <Card><h2 className="font-bold">{title}</h2>
    {rows.length === 0 ? <p className="mt-2 text-sm text-amber-800">Nothing documented.</p> :
      <table className="mt-2 w-full text-sm"><thead><tr className="text-left text-xs text-slate-500"><th className="py-1">Item</th><th></th><th>Source</th><th>Age</th></tr></thead>
        <tbody>{rows.map((r, i) => <tr key={i} className="border-t"><td className="py-1.5 pr-2">{label(r)}</td><td>{value(r)}</td>
          <td className="text-xs text-slate-500">{r.source_id}</td><td><FreshnessBadge iso={r.observed_at} /></td></tr>)}</tbody></table>}
  </Card>;
}

export default function ProviderPage() { return <Suspense fallback={<Loading />}><Detail /></Suspense>; }
