"use client";

import Link from "next/link";
import {useRouter} from "next/navigation";
import {useState} from "react";
import {providerRouteQuery, type City} from "../lib/api/client";
import {btnGhost, btnPrimary, input} from "./ui";

export default function RouteSearch({cities, origin = "", destination = "", loading = false, allowSwap = false}: {
  cities: City[]; origin?: string; destination?: string; loading?: boolean; allowSwap?: boolean;
}) {
  const router = useRouter();
  const [from, setFrom] = useState(origin);
  const [to, setTo] = useState(destination);
  const [swaps, setSwaps] = useState(0);
  const valid = Boolean(!loading && from && to && from !== to);

  return <form className="route-search" aria-busy={loading || undefined} onSubmit={event => {
    event.preventDefault();
    if (valid) router.push(`/providers?${providerRouteQuery(from, to)}`);
  }}>
    <label>
      Pickup city
      <select className={input} value={from} onChange={event => setFrom(event.target.value)} disabled={loading} required>
        <option value="">{loading ? "Loading cities…" : "Select city"}</option>
        {cities.map(city => <option key={city.city_id} value={city.city_id} disabled={city.city_id === to}>{city.name}</option>)}
      </select>
    </label>
    <label>
      Delivery city
      <select className={input} value={to} onChange={event => setTo(event.target.value)} disabled={loading} required>
        <option value="">{loading ? "Loading cities…" : "Select city"}</option>
        {cities.map(city => <option key={city.city_id} value={city.city_id} disabled={city.city_id === from}>{city.name}</option>)}
      </select>
    </label>
    <div className="route-search-actions">
      {allowSwap && <button type="button" className={`${btnGhost} home-route-swap`} aria-label="Swap pickup and delivery cities"
        title="Swap pickup and delivery cities" disabled={loading || !(from || to)} onClick={() => {
          setFrom(to);
          setTo(from);
          setSwaps(count => count + 1);
        }}><span key={swaps} data-swapped={swaps > 0} aria-hidden="true">⇄</span></button>}
      <button className={btnPrimary} disabled={!valid}>Find route providers</button>
      {origin && destination && <Link className={btnGhost} href="/providers">Clear route</Link>}
    </div>
  </form>;
}
