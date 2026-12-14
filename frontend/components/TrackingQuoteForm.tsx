"use client";

import {useEffect, useState, type FormEvent} from "react";
import {ApiError, estimateTrackingDemo, getTrackingDemoPlaces, type TrackingDemoEstimate, type TrackingDemoPlace} from "../lib/api/client";
import {btnPrimary, Card, input} from "./ui";

export default function TrackingQuoteForm({onEstimate}: {onEstimate: (estimate: TrackingDemoEstimate) => void}) {
  const [places, setPlaces] = useState<TrackingDemoPlace[]>([]);
  const [attempt, setAttempt] = useState(0);
  const [placeError, setPlaceError] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [phoneInvalid, setPhoneInvalid] = useState(false);
  const cities = [...new Set(places.map(place => place.city))];

  useEffect(() => {
    let active = true;
    getTrackingDemoPlaces().then(items => {if (active) setPlaces(items);})
      .catch(() => {if (active) setPlaceError(true);});
    return () => {active = false;};
  }, [attempt]);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return;
    const form = event.currentTarget;
    const fields = new FormData(form);
    const pickup = String(fields.get("pickup"));
    const dropoff = String(fields.get("dropoff"));
    const phone = String(fields.get("phone") ?? "").replace(/[\s()-]/g, "");
    setError("");
    setPhoneInvalid(false);
    if (pickup === dropoff) {
      setError("Choose different pickup and drop-off locations.");
      return;
    }
    if (!/^(?:\+91|91|0)?[6-9]\d{9}$/.test(phone)) {
      setPhoneInvalid(true);
      setError("Enter a valid 10-digit Indian mobile number, with or without +91.");
      return;
    }
    setBusy(true);
    try {
      const estimate = await estimateTrackingDemo(pickup, dropoff, fields.get("handling") === "protective" ? "protective" : "standard");
      (form.elements.namedItem("phone") as HTMLInputElement).value = "";
      onEstimate(estimate);
    } catch (reason) {
      setError(reason instanceof ApiError && reason.status === 422 ? reason.message : "Could not calculate the trip. Try again.");
    } finally {
      setBusy(false);
    }
  }

  return <Card className="space-y-4">
    <div>
      <h2 className="text-xl font-bold">Estimate a shipment trip</h2>
      <p className="mt-1 text-sm text-slate-600">Choose neighbourhoods within Chennai or Bengaluru, or across both cities, to see the road route, demo driver match, and fare.</p>
    </div>
    {placeError && <p role="alert" className="text-sm text-slate-700">The location list could not load. <button type="button" className="text-link"
      onClick={() => {setPlaceError(false); setAttempt(count => count + 1);}}>Retry locations</button></p>}
    <form className="space-y-4" onSubmit={submit} aria-busy={busy}>
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {[["pickup", "Pickup location"], ["dropoff", "Drop-off location"]].map(([name, label]) =>
          <label key={name} className="space-y-1 text-sm font-medium">
            <span>{label}</span>
            <select name={name} className={input} defaultValue="" required disabled={!places.length || busy}>
              <option value="">{places.length ? "Select a neighbourhood" : "Loading locations…"}</option>
              {cities.map(city => <optgroup key={city} label={city}>
                {places.filter(place => place.city === city).map(place => <option key={place.id} value={place.id}>{place.name}</option>)}
              </optgroup>)}
            </select>
          </label>)}
        <label className="space-y-1 text-sm font-medium">
          <span>Phone number</span>
          <input name="phone" className={input} type="tel" inputMode="tel" maxLength={20} required disabled={busy}
            placeholder="10-digit mobile number" aria-invalid={phoneInvalid || undefined} aria-describedby="tracking-phone-note"
            onChange={() => {if (phoneInvalid) {setPhoneInvalid(false); setError("");}}} />
        </label>
        <label className="space-y-1 text-sm font-medium">
          <span>Handling</span>
          <select name="handling" className={input} disabled={busy}>
            <option value="standard">Standard</option>
            <option value="protective">Protective packing</option>
          </select>
        </label>
      </div>
      {error && <p role="alert" className="text-sm font-medium text-red-700">{error}</p>}
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
        <button className={btnPrimary} disabled={!places.length || busy}>{busy ? "Calculating…" : "Calculate ETA and fare"}</button>
        <p id="tracking-phone-note" className="text-xs text-slate-600">Your phone number stays in this browser. This estimate creates no booking.</p>
      </div>
    </form>
  </Card>;
}
