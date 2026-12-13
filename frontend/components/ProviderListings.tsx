import Link from "next/link";
import {DataStatusBadge, Empty} from "./ui";
import type {ProviderListing} from "../lib/api/client";

export function ProviderMark({name}: {name: string}) {
  const [first = "", second] = name.trim().split(/\s+/);
  const initials = second ? Array.from(first)[0] + Array.from(second)[0] : Array.from(first).slice(0, 2).join("");
  return <span className="provider-mark" aria-hidden="true">{initials.toLocaleUpperCase("en-IN")}</span>;
}

export default function ProviderListings({providers, routeSelected, routeQuery}: {
  providers: ProviderListing[]; routeSelected?: boolean; routeQuery?: string;
}) {
  if (providers.length === 0) {
    return <Empty title={routeSelected ? "No advertised providers for this route." : "No providers are listed yet."} />;
  }

  return <ul className="provider-grid">
    {[...providers].sort((a, b) => a.name.localeCompare(b.name)).map(provider =>
      <li key={provider.provider_id} className="provider-tile">
        <div className="provider-tile-identity">
          <ProviderMark name={provider.name} />
          <h3>
            <Link href={"/providers/" + encodeURIComponent(provider.provider_id) + (routeQuery ? "?" + routeQuery : "")}>
              {provider.name}<span className="provider-tile-arrow" aria-hidden="true">↗</span>
            </Link>
          </h3>
        </div>
        {routeSelected ? <div className="provider-tile-copy">
          {provider.routes.map(route => <div key={route.route_id}>
            <p>{route.scope}</p>
            {route.source_url && /^https?:[/][/]/i.test(route.source_url) &&
              <a className="text-link" href={route.source_url}>Route source</a>}
          </div>)}
        </div> : provider.description && <p className="provider-tile-copy">{provider.description}</p>}
        <div className="provider-tile-meta">
          <DataStatusBadge status={provider.data_status} />
          {!routeSelected && provider.routes.length > 0 && <span>
            {provider.routes.length} advertised {provider.routes.length === 1 ? "route" : "routes"}
          </span>}
        </div>
      </li>)}
  </ul>;
}
