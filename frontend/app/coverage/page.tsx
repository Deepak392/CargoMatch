"use client";

import Link from "next/link";
import {useEffect, useState} from "react";
import {Empty, ErrorView, Loading} from "../../components/ui";
import {getProviders, providerRouteQuery, type ProviderListing} from "../../lib/api/client";

function routesByPickup(providers: ProviderListing[]) {
  const pickups = new Map<string, Map<string, {origin: string; destination: string; providers: Set<string>}>>();
  for (const provider of providers) {
    for (const route of provider.routes) {
      if (route.origin_city_id === route.destination_city_id) continue;
      const destinations = pickups.get(route.origin_name) ?? new Map();
      if (!pickups.has(route.origin_name)) pickups.set(route.origin_name, destinations);
      const destination = destinations.get(route.destination_name) ?? {
        origin: route.origin_city_id, destination: route.destination_city_id, providers: new Set<string>(),
      };
      destination.providers.add(provider.provider_id);
      destinations.set(route.destination_name, destination);
    }
  }
  return [...pickups].sort(([a], [b]) => a.localeCompare(b));
}

export default function Coverage() {
  const [providers, setProviders] = useState<ProviderListing[] | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    let ignore = false;
    setError(null);
    getProviders().then(rows => { if (!ignore) setProviders(rows); })
      .catch(error => { if (!ignore) setError(error); });
    return () => { ignore = true; };
  }, [attempt]);

  const coverage = providers ? routesByPickup(providers) : null;
  return <div className="space-y-6">
    <header className="page-intro">
      <h1>Intercity coverage</h1>
      <p>Select a delivery city under your pickup city to view providers that advertise service in that direction.</p>
      <p className="page-intro-note">Check shipment-specific availability and handling requirements with the provider.</p>
    </header>
    {error ? <ErrorView error={error} retry={() => setAttempt(count => count + 1)} /> : !coverage ?
      <Loading label="Loading route coverage…" /> : coverage.length === 0 ?
      <Empty title="No intercity routes are listed yet." /> :
      <section aria-labelledby="city-coverage-heading">
        <div className="section-heading"><h2 id="city-coverage-heading">Browse by pickup city</h2></div>
        <div className="coverage-grid">
          {coverage.map(([pickup, destinations]) => <section key={pickup} className="cm-card coverage-card" aria-label={`Pickup from ${pickup}`}>
            <h3>{pickup}</h3>
            <ul>{[...destinations].sort(([a], [b]) => a.localeCompare(b)).map(([name, route]) =>
              <li key={route.destination}>
                <Link href={`/providers?${providerRouteQuery(route.origin, route.destination)}`}>
                  <span>{name}</span>
                  <span className="route-count">{route.providers.size} {route.providers.size === 1 ? "provider" : "providers"} <span aria-hidden="true">↗</span></span>
                </Link>
              </li>)}</ul>
          </section>)}
        </div>
      </section>}
  </div>;
}
