"use client";

import {useState} from "react";
import {getProviderEvidence, type ProviderEvidence, type PublicCitation} from "../lib/api/client";
import {formatDate} from "../lib/format";
import {Badge, btnGhost, Card, ErrorView, Loading} from "./ui";

function Citation({source}: {source: PublicCitation}) {
  return <details className="mt-2">
    <summary className="w-fit cursor-pointer text-sm font-semibold text-brand">Citation {source.id}</summary>
    <div className="mt-2 rounded-md bg-slate-50 p-3 text-sm">
      <a className="text-link" href={source.source_url}>{source.source_title}</a>
      <p className="mt-1 text-xs text-slate-600">Recorded {formatDate(source.observed_at)} · {source.source_id}</p>
      {source.stale && <Badge tone="amber">Older than 180 days</Badge>}
    </div>
  </details>;
}

export default function ProviderEvidencePanel({providerId}: {providerId: string}) {
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [evidence, setEvidence] = useState<ProviderEvidence | null>(null);
  const [error, setError] = useState<unknown>(null);

  async function load() {
    setBusy(true);
    setError(null);
    try { setEvidence(await getProviderEvidence(providerId)); }
    catch (reason) { setError(reason); }
    finally { setBusy(false); }
  }

  function toggle() {
    setOpen(!open);
    if (!open && !evidence && !busy) void load();
  }

  return <Card className="provider-detail-card">
    <div className="provider-section-heading">
      <h2 id="provider-evidence-title">Provider evidence</h2>
      <button type="button" className={btnGhost} onClick={toggle} aria-expanded={open} aria-controls="provider-evidence-content">
        {open ? "Hide provider evidence" : "View provider evidence"}
      </button>
    </div>
    <div id="provider-evidence-content" hidden={!open} className="mt-4 space-y-5" aria-labelledby="provider-evidence-title">
      {busy && <Loading label="Gathering public provider evidence…" />}
      {error ? <ErrorView error={error} retry={load} /> : null}
      {evidence && <>
        <div className="flex flex-wrap items-center gap-2">
          <Badge tone="violet">Publicly listed</Badge>
        </div>
        {evidence.excerpts.length > 0 && <section aria-labelledby="provider-excerpts">
          <h3 id="provider-excerpts" className="font-semibold">Services and handling</h3>
          <p className="mt-1 text-sm text-slate-600">Excerpts from CargoMatch’s public-source notes.</p>
          <ul className="mt-3 grid gap-3 md:grid-cols-2">
            {evidence.excerpts.map(item => <li key={item.id} className="rounded-lg border border-slate-200 p-3 text-sm">
              <p>{item.text}</p><Citation source={item} />
            </li>)}
          </ul>
        </section>}
        {evidence.routes.length > 0 && <section aria-labelledby="provider-evidence-routes">
          <h3 id="provider-evidence-routes" className="font-semibold">Advertised coverage</h3>
          <ul className="mt-3 grid gap-3 md:grid-cols-2">
            {evidence.routes.map(route => <li key={route.id} className="rounded-lg border border-slate-200 p-3 text-sm">
              <p className="font-semibold">{route.origin} to {route.destination}</p>
              <p className="mt-1 text-slate-600">{route.scope}</p><Citation source={route} />
            </li>)}
          </ul>
          {evidence.route_count > evidence.routes.length &&
            <a className="text-link mt-3 inline-block text-sm" href="#provider-advertised-routes">See all {evidence.route_count} advertised routes</a>}
        </section>}
        {!evidence.excerpts.length && <p className="text-sm text-slate-600">
          {evidence.routes.length ? "No public source notes on specialist handling are available for this provider."
            : "No public evidence with a source link is available for this provider."}
        </p>}
      </>}
    </div>
  </Card>;
}
