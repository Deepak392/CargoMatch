"use client";

import Link from "next/link";
import {useParams, useSearchParams} from "next/navigation";
import {Suspense, useEffect, useState, type ReactNode} from "react";
import ProviderEvidencePanel from "../../../components/ProviderEvidencePanel";
import {ProviderMark} from "../../../components/ProviderListings";
import {btnGhost, Card, DataStatusBadge, ErrorView, FreshnessBadge, Loading, TriBadge} from "../../../components/ui";
import {getProvider, providerRouteQuery, type Provider} from "../../../lib/api/client";
import {codeLabel, formatDate} from "../../../lib/format";

type Row = Record<string, unknown> & {source_id?: string; data_status?: string; observed_at?: string | null};
type Source = Provider["sources"][number];
type FactGroup = {title: string; rows: Row[]; label: (row: Row) => string; value?: (row: Row) => ReactNode};

function publicUrl(url: string | null | undefined): url is string {
  return Boolean(url && /^https?:[/][/]/i.test(url));
}

function Details({provider: p, backHref, backLabel}: {provider: Provider; backHref: string; backLabel: string}) {
  const routes = p.routes ?? [];
  const docs = (p.service_document ?? []) as Row[];
  const sourceLinks = (p.sources ?? []).filter(source => publicUrl(source.url));
  const bySource = new Map(sourceLinks.map(source => [source.source_id, source]));
  const groups: FactGroup[] = [
    {title: "Handling capabilities", rows: p.provider_capability ?? [], label: r => codeLabel(String(r.capability_code)),
      value: r => <TriBadge value={String(r.available)} />},
    {title: "Cargo types", rows: p.provider_cargo_support ?? [], label: r => codeLabel(String(r.cargo_code)),
      value: r => <TriBadge value={String(r.supported)} />},
    {title: "Service area", rows: (p.provider_service_area ?? []) as Row[],
      label: r => codeLabel(String(r.area_id)), value: r => codeLabel(String(r.area_type))},
    {title: "Vehicles", rows: (p.vehicle ?? []) as Row[], label: r => codeLabel(String(r.vehicle_category)),
      value: r => <span>{r.payload_kg ? String(r.payload_kg) + " kg" : "Payload undocumented"}
        {" · Enclosed " + String(r.enclosed ?? "unknown")}</span>},
  ];
  const documented = groups.filter(group => group.rows.length > 0);
  const missing = groups.filter(group => group.rows.length === 0).map(group => group.title.toLowerCase());
  const hasSources = sourceLinks.length > 0 || docs.length > 0;

  return <div className="provider-profile">
    <Link href={backHref} className="provider-back"><span aria-hidden="true">←</span> {backLabel}</Link>
    <header className="provider-profile-header">
      <ProviderMark name={p.name} />
      <div className="provider-profile-heading">
        <DataStatusBadge status={p.data_status} />
        <h1>{p.name}</h1>
        {p.description && <p>{p.description}</p>}
      </div>
      {publicUrl(p.website) &&
        <a className={btnGhost + " provider-website"} href={p.website}>Visit provider website <span aria-hidden="true">↗</span></a>}
    </header>
    <div className="provider-profile-layout">
      <aside className="provider-profile-sidebar">
        <nav className="cm-card provider-profile-nav" aria-label="On this profile">
          <h2>On this profile</h2>
          <a href="#provider-evidence-title">Provider evidence</a>
          {routes.length > 0 && <a href="#provider-advertised-routes">Advertised routes</a>}
          <a href="#provider-service-details">Service details</a>
          {hasSources && <a href="#provider-sources">Sources and documents</a>}
        </nav>
        <div className="provider-profile-meta">
          <dl>
            <div><dt>Provider ID</dt><dd>{p.provider_id}</dd></div>
            {p.base_locality_id && <div><dt>Base location</dt><dd>{codeLabel(p.base_locality_id)}</dd></div>}
            {p.last_updated_at && <div><dt>Profile updated</dt><dd>{formatDate(p.last_updated_at)}</dd></div>}
            {p.last_verified_at && <div><dt>Last verified</dt><dd>{formatDate(p.last_verified_at)}</dd></div>}
          </dl>
        </div>
      </aside>
      <div className="provider-profile-content">
        {p.data_status === "source_listed" && <p className="provider-public-note">
          <strong>Website-listed information.</strong> Confirm shipment fit, pricing, and availability directly with the provider.
        </p>}
        <ProviderEvidencePanel key={p.provider_id} providerId={p.provider_id} />
        {routes.length > 0 && <Card className="provider-detail-card">
          <div className="provider-section-heading">
            <h2 id="provider-advertised-routes">Advertised intercity routes</h2>
            <span>{routes.length} {routes.length === 1 ? "route" : "routes"}</span>
          </div>
          <ul className="provider-profile-routes">
            {routes.map(route => <li key={route.route_id}>
              <h3>{route.origin_name} <span aria-hidden="true">→</span><span className="sr-only">to</span> {route.destination_name}</h3>
              <p>{route.scope}</p>
              {publicUrl(route.source_url) && <a className="text-link" href={route.source_url}>{route.source_title}</a>}
            </li>)}
          </ul>
        </Card>}
        <Card className="provider-detail-card">
          <div className="provider-section-heading"><h2 id="provider-service-details">Service details</h2></div>
          {documented.length > 0 ? <>
            <p className="provider-section-note">Facts older than 180 days are treated as unknown for shipment matching.</p>
            <div className="provider-fact-groups">
              {documented.map(group => <FactTable key={group.title} group={group} sources={bySource} />)}
            </div>
            {missing.length > 0 && <p className="provider-section-note">Undocumented for this provider: {missing.join(", ")}.</p>}
          </> : <p className="provider-section-note">Structured cargo, handling, service-area, and vehicle details are not documented.</p>}
        </Card>
        {hasSources && <Card className="provider-detail-card">
          <div className="provider-section-heading"><h2 id="provider-sources">Sources and documents</h2></div>
          {sourceLinks.length > 0 && <ul className="provider-source-list">
            {sourceLinks.map(source => <li key={source.source_id}>
              <a href={source.url ?? undefined}>{source.title}<span aria-hidden="true">↗</span></a>
              <span>{source.source_id}</span>
            </li>)}
          </ul>}
          {docs.length > 0 && <div className="provider-documents">
            <h3>Service documents</h3>
            {docs.map(d => <details key={String(d.document_id)}>
              <summary><span>{String(d.title)}</span><DataStatusBadge status={d.data_status} /></summary>
              <p>{String(d.text)}</p>
            </details>)}
          </div>}
        </Card>}
      </div>
    </div>
  </div>;
}

function FactTable({group, sources}: {group: FactGroup; sources: Map<string, Source>}) {
  const {title, rows, label, value} = group;
  return <section className="provider-fact-group">
    <h3>{title}</h3>
    <div className="cm-table-wrap" tabIndex={0} role="region" aria-label={title}>
      <table className="cm-table text-sm">
        <thead><tr><th scope="col">Item</th>{value && <th scope="col">Details</th>}
          <th scope="col">Source</th><th scope="col">Age</th></tr></thead>
        <tbody>{rows.map((row, i) => {
          const source = row.source_id ? sources.get(row.source_id) : undefined;
          return <tr key={i}>
            <td>{label(row)}</td>{value && <td>{value(row)}</td>}
            <td>{source?.url ? <a href={source.url} className="text-link" title={source.title}>{source.source_id}</a> : row.source_id}</td>
            <td><FreshnessBadge iso={row.observed_at} /></td>
          </tr>;
        })}</tbody>
      </table>
    </div>
  </section>;
}

function Detail() {
  const {id} = useParams<{id: string}>();
  const search = useSearchParams();
  const run = search.get("run");
  const origin = search.get("origin");
  const destination = search.get("destination");
  const [provider, setProvider] = useState<Provider | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [attempt, setAttempt] = useState(0);
  const loadedId = provider?.provider_id;
  useEffect(() => {
    let ignore = false;
    setError(null);
    getProvider(id).then(result => {if (!ignore) setProvider(result);})
      .catch(reason => {if (!ignore) setError(reason);});
    return () => {ignore = true;};
  }, [id, attempt]);
  useEffect(() => {
    if (loadedId !== id) return;
    const frame = window.requestAnimationFrame(() => {
      const anchor = document.getElementById(window.location.hash.slice(1));
      if (anchor) anchor.scrollIntoView();
      else window.scrollTo(0, 0);
    });
    return () => window.cancelAnimationFrame(frame);
  }, [id, loadedId]);

  if (error) return <ErrorView error={error} retry={() => setAttempt(value => value + 1)} />;
  if (!provider || provider.provider_id !== id) return <Loading label="Loading provider profile…" />;
  const backHref = run ? "/results/" + encodeURIComponent(run)
    : origin && destination ? "/providers?" + providerRouteQuery(origin, destination) : "/providers";
  return <Details provider={provider} backHref={backHref} backLabel={run ? "Back to results" : "Back to providers"} />;
}

export default function ProviderPage() {
  return <Suspense fallback={<Loading label="Loading provider profile…" />}><Detail /></Suspense>;
}
