"use client";

import Link from "next/link";
import {useEffect, useState} from "react";
import {getProviders, providerRouteQuery, type CityPair, type ProviderListing} from "../lib/api/client";
import {btnGhost, ErrorView, Loading} from "./ui";
import ProviderListings from "./ProviderListings";

export default function RouteProviders({route, cargo}: {route: CityPair; cargo?: string | null}) {
  const [providers, setProviders] = useState<ProviderListing[] | null>(null);
  const [error, setError] = useState<unknown>(null);
  const {origin_city_id: origin, destination_city_id: destination} = route;
  useEffect(() => {
    let cancelled = false;
    getProviders(origin, destination).then(rows => {if (!cancelled) setProviders(rows);})
      .catch(err => {if (!cancelled) setError(err);});
    return () => {cancelled = true;};
  }, [origin, destination]);
  const relevant = providers?.map(provider => ({
    ...provider,
    routes: provider.routes.filter(item => !cargo || !item.cargo_code || item.cargo_code === cargo),
  })).filter(provider => provider.routes.length > 0);

  return <section className="space-y-4" aria-labelledby="route-providers-heading">
    <div className="flex flex-wrap items-start justify-between gap-3">
      <div>
        <h2 className="text-xl font-bold" id="route-providers-heading">Advertised providers for {route.origin_name} → {route.destination_name}</h2>
        <p className="mt-1 text-sm text-slate-600">Check the listed service scope with the provider for your cargo and addresses.</p>
      </div>
      <Link className={btnGhost} href={`/providers?${providerRouteQuery(origin, destination)}`}>Open route directory</Link>
    </div>
    {error ? <ErrorView error={error} /> : relevant ? <ProviderListings providers={relevant} routeSelected
      routeQuery={providerRouteQuery(origin, destination)} /> : <Loading label="Loading route providers…" />}
  </section>;
}
