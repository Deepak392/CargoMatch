"use client";

import Image from "next/image";
import Link from "next/link";
import {useSearchParams} from "next/navigation";
import {Suspense, useEffect, useState} from "react";
import ProviderListings from "../../components/ProviderListings";
import RouteSearch from "../../components/RouteSearch";
import {Empty, ErrorView, input, Loading} from "../../components/ui";
import {getProviders, getReference, providerRouteQuery, type City, type ProviderListing} from "../../lib/api/client";

function Directory() {
  const params = useSearchParams();
  const origin = params.get("origin") ?? "";
  const destination = params.get("destination") ?? "";
  const [cities, setCities] = useState<City[] | null>(null);
  const [providers, setProviders] = useState<ProviderListing[] | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [cityError, setCityError] = useState<unknown>(null);
  const [retryCount, setRetryCount] = useState(0);
  const [search, setSearch] = useState("");

  useEffect(() => {
    let ignore = false;
    setCityError(null);
    getReference<City>("cities").then(rows => {if (!ignore) setCities(rows);})
      .catch(err => {if (!ignore) setCityError(err);});
    return () => {ignore = true;};
  }, [retryCount]);

  useEffect(() => {
    let ignore = false;
    setError(null);
    setProviders(null);
    getProviders(origin, destination).then(rows => {if (!ignore) setProviders(rows);})
      .catch(err => {if (!ignore) setError(err);});
    return () => {ignore = true;};
  }, [origin, destination, retryCount]);

  const selected = Boolean(origin && destination);
  const cityName = (id: string) => cities?.find(city => city.city_id === id)?.name;
  const from = cityName(origin);
  const to = cityName(destination);
  const retry = () => setRetryCount(count => count + 1);
  const query = search.trim().toLocaleLowerCase("en-IN");
  const visibleProviders = providers?.filter(provider =>
    !query || (provider.name + " " + (provider.description ?? "")).toLocaleLowerCase("en-IN").includes(query));

  return <div className="provider-directory">
    <header className="provider-directory-hero">
      <div>
        <h1>Provider directory</h1>
        <p>Find specialist packing and transport providers and review the services and routes they publish.</p>
      </div>
      <div className="provider-directory-image" aria-hidden="true">
        <Image src="/it-equipment-loading.webp" alt="" fill sizes="(max-width: 47.99rem) 1px, (max-width: 76rem) 42vw, 31rem" />
      </div>
    </header>
    <div className="provider-directory-layout">
      <section className="cm-card provider-route-filters" aria-labelledby="routes-heading">
        <h2 id="routes-heading">Filter by intercity route</h2>
        <p>Choose pickup and delivery cities to check advertised coverage in that direction.</p>
        {cityError ? <ErrorView error={cityError} retry={retry} /> : cities ?
          <RouteSearch key={origin + ":" + destination} cities={cities} origin={origin} destination={destination} /> :
          <Loading label="Loading cities…" />}
        <Link className="text-link provider-coverage-link" href="/coverage">Explore coverage <span aria-hidden="true">↗</span></Link>
      </section>
      <section className="provider-directory-results" aria-labelledby="directory-results">
        <div className="provider-results-bar">
          <div>
            <h2 id="directory-results">{selected && from && to ? from + " → " + to : "Listed providers"}</h2>
            {providers && visibleProviders && <p role="status">
              {query ? visibleProviders.length + " of " + providers.length + " providers"
                : providers.length + (providers.length === 1 ? " provider" : " providers")}
            </p>}
          </div>
          <label className="provider-name-search">
            <span>Search providers</span>
            <input className={input} type="search" value={search} onChange={event => setSearch(event.target.value)}
              placeholder="Name or service" />
          </label>
        </div>
        {error ? <ErrorView error={error} retry={retry} /> : !visibleProviders ? <Loading label="Loading providers…" /> :
          query && Boolean(providers?.length) && !visibleProviders.length
            ? <Empty title="No providers match your search."><button type="button" className="text-link"
              onClick={() => setSearch("")}>Clear search</button></Empty>
            : <ProviderListings providers={visibleProviders} routeSelected={selected}
              routeQuery={selected ? providerRouteQuery(origin, destination) : undefined} />}
      </section>
    </div>
  </div>;
}

export default function ProvidersPage() {
  return <Suspense fallback={<Loading label="Loading directory…" />}><Directory /></Suspense>;
}
