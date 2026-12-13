"use client";

import {useCallback, useEffect, useState, type FormEvent} from "react";
import {Badge, btnGhost, btnPrimary, Card, input} from "../../../components/ui";
import {ApiError, dispatchCall, getReference, type Code, type DispatchDesk, type DispatchDriver,
  type DispatchJob, type DispatchPreview} from "../../../lib/api/client";
import {codeLabel} from "../../../lib/format";
import FleetSources from "./FleetSources";

const clock = new Intl.DateTimeFormat("en-IN", {dateStyle: "medium", timeStyle: "short"});
const kilometres = (meters: number) => `${(meters / 1000).toFixed(1)} km`;
const duration = (seconds: number) => `${(seconds / 60).toFixed(1)} min`;
function dateInput(iso?: string) {
  if (!iso) return "";
  const date = new Date(iso);
  return new Date(date.getTime() - date.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
}

export default function DispatchPage() {
  const [desk, setDesk] = useState<DispatchDesk | null>(null);
  const [preview, setPreview] = useState<DispatchPreview | null>(null);
  const [caps, setCaps] = useState<Code[]>([]);
  const [driver, setDriver] = useState<DispatchDriver>();
  const [job, setJob] = useState<DispatchJob>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [createdLink, setCreatedLink] = useState("");
  const [queuedReference, setQueuedReference] = useState("");
  useEffect(() => {
    const ref = new URLSearchParams(window.location.search).get("reference") ?? "";
    if (/^CM-[A-Z0-9]{8}$/.test(ref)) setQueuedReference(ref);
  }, []);

  const run = useCallback(async <T,>(action: string, data: object | undefined, success: (value: T) => void) => {
    setBusy(true);
    setError("");
    setMessage("");
    try { success(await dispatchCall<T>(action, data)); }
    catch (exception) { setError(exception instanceof ApiError ? exception.message : "Could not reach the dispatch desk."); }
    finally { setBusy(false); }
  }, []);

  const refresh = useCallback(() => {
    void run<DispatchDesk>("", undefined, value => {
      setDesk(value);
      setPreview(null);
      getReference<Code>("capabilities").then(setCaps).catch(() => setError("Handling options could not be loaded. Refresh the desk."));
    });
  }, [run]);
  useEffect(refresh, [refresh]);
  function save(action: string, data: object, notice: string) {
    void run<DispatchDesk>(action, data, value => {
      setDesk(value);
      setPreview(null);
      setMessage(notice);
    });
  }
  function submitDriver(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const identity = {
      driver_id: String(form.get("driver_id")).trim().toUpperCase(),
      name: String(form.get("name")),
      vehicle_id: String(form.get("vehicle_id")),
      capabilities: form.getAll("capabilities").map(String),
    };
    if ((event.nativeEvent as SubmitEvent).submitter?.getAttribute("value") === "check-in") {
      setCreatedLink("");
      void run<{token: string; expires_at: string; portal_origin?: string | null}>("/check-in-links", identity, result => {
        setCreatedLink(`${result.portal_origin || window.location.origin}/driver/check-in#${result.token}`);
        setPreview(null);
        setDesk(current => current && {...current,
          checkins: [...(current.checkins ?? []).filter(link => link.driver_id !== identity.driver_id),
            {driver_id: identity.driver_id, name: identity.name, expires_at: result.expires_at}],
          drivers: current.drivers.map(entry => entry.driver_id === identity.driver_id ? {...entry, available: false} : entry),
        });
        setMessage("Private driver link created.");
      });
      return;
    }
    const body: DispatchDriver = {
      ...identity,
      lat: Number(form.get("lat")), lon: Number(form.get("lon")),
      location_at: new Date(String(form.get("location_at"))).toISOString(),
      available_until: new Date(String(form.get("available_until"))).toISOString(),
      available: form.has("available"), opted_in: form.has("opted_in"),
    };
    setCreatedLink("");
    save("/drivers", body, "Driver roster updated.");
  }
  function submitJob(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const body: DispatchJob = {reference: String(form.get("reference")).trim().toUpperCase(),
      pickup_lat: Number(form.get("pickup_lat")), pickup_lon: Number(form.get("pickup_lon")),
      delivery_lat: Number(form.get("delivery_lat")), delivery_lon: Number(form.get("delivery_lon")),
      pickup_from: new Date(String(form.get("pickup_from"))).toISOString(),
      pickup_by: new Date(String(form.get("pickup_by"))).toISOString(),
      delivery_from: new Date(String(form.get("delivery_from"))).toISOString(),
      delivery_by: new Date(String(form.get("delivery_by"))).toISOString(),
      loading_minutes: Number(form.get("loading_minutes")), unloading_minutes: Number(form.get("unloading_minutes")),
    };
    save("/jobs", body, "Dispatch details saved.");
  }
  const active = desk?.offers.filter(offer => ["accepted", "offered"].includes(offer.status)) ?? [];
  const history = desk?.offers.filter(offer => !["accepted", "offered"].includes(offer.status)) ?? [];

  return <div className="space-y-6">
    <header className="page-intro">
      <h1>{desk?.intercity_enabled ? "Dispatch desk" : "Chennai dispatch desk"}</h1>
      <p>{desk?.intercity_enabled ? "Match drivers for local Chennai shipments and the Chennai → Bengaluru pilot." :
        "Match drivers for local Chennai shipments."} Preview assignments before sending offers.</p>
    </header>
    <button className={btnGhost} disabled={busy} onClick={refresh}>Refresh desk</button>
    {error && <p role="alert" className="cm-notice" data-tone="red">{error}</p>}
    {message && <p role="status" className="cm-notice" data-tone="green">{message}</p>}
    {busy && <p role="status" className="text-sm text-slate-600">Working…</p>}
    {desk && <>
      {!desk.router_configured && <p className="cm-notice" data-tone="amber">Configure a driving route service before previewing or reserving matches.</p>}
      <FleetSources />
      <Card className="space-y-4">
        <div className="section-heading">
          <div><h2>Batch suggestions</h2><p>Includes ready shipments with pickups starting within 30 minutes and driver locations updated within 10 minutes.</p></div>
          <button className={btnPrimary} disabled={busy || !desk.router_configured}
            onClick={() => void run<DispatchPreview>("/preview", {}, setPreview)}>Preview batch</button>
        </div>
        {preview && <>
          <p className="text-sm text-slate-600">{preview.jobs_considered} ready shipments · {preview.drivers_considered} available drivers considered</p>
          <div className="grid gap-3 sm:grid-cols-2">
            {([["Batch assignment", preview.optimized], ["Fastest-driver baseline", preview.baseline]] as const).map(([title, data]) =>
              <div key={title} className="rounded-lg border border-slate-200 p-3">
                <p className="font-semibold">{title}</p>
                <p className="mt-1 text-sm">{data.matches} matched · {duration(data.pickup_seconds)} total drive to pickup · {kilometres(data.empty_meters)} empty travel</p>
              </div>)}
          </div>
          {preview.suggestions.length === 0 && <p className="text-sm">No feasible assignments in this batch.</p>}
          <ul className="divide-y">
            {preview.suggestions.map(match => <li className="flex flex-wrap items-center justify-between gap-2 py-3" key={match.reference}>
              <div><p className="font-semibold">{match.reference} · {match.driver_name}</p>
                <p className="text-sm text-slate-600">{duration(match.pickup_seconds)} drive to pickup · {kilometres(match.pickup_meters)}</p>
                <p className="text-sm text-slate-600">Pickup {clock.format(new Date(match.pickup_at))} · Delivery {clock.format(new Date(match.delivery_at))}</p>
              </div>
              <button className={btnGhost} disabled={busy}
                onClick={() => save("/offers", {reference: match.reference, driver_id: match.driver_id}, "Driver reserved. Contact the driver and confirm before the reservation expires.")}>
                Reserve driver
              </button>
            </li>)}
          </ul>
          {preview.unmatched.length > 0 && <div><h3 className="font-semibold">Needs review</h3><ul className="text-sm">
            {preview.unmatched.map(({reference, reason}) => <li key={reference}>{reference} · {reason}</li>)}
          </ul></div>}
        </>}
      </Card>

      <Card className="space-y-3">
        <h2 className="text-xl font-bold">Offers and assignments</h2>
        {active.length === 0 && <p className="text-sm text-slate-600">No active offers or assignments.</p>}
        <ul className="divide-y">{active.map(offer => <li key={offer.offer_id} className="space-y-2 py-3">
          <p className="font-semibold">{offer.reference} · {offer.driver_name} <Badge tone={offer.status === "accepted" ? "green" : "amber"}>{codeLabel(offer.status)}</Badge></p>
          {offer.status === "offered" && <form className="space-y-2" onSubmit={event => {
            event.preventDefault();
            const note = String(new FormData(event.currentTarget).get("note")).trim();
            if (note.length >= 10) save(`/offers/${offer.offer_id}`, {action: "accept", note}, "Driver acceptance recorded.");
          }}>
            <p className="text-sm text-slate-600">Reservation expires {clock.format(new Date(offer.expires_at))}.</p>
            <label className="block max-w-xl text-sm">How the driver accepted
              <input className={input} name="note" required minLength={10} maxLength={400} />
            </label>
            <div className="flex flex-wrap gap-2">
              <button className={btnPrimary} disabled={busy}>Record acceptance</button>
              <button className={btnGhost} type="button" disabled={busy}
                onClick={() => save(`/offers/${offer.offer_id}`, {action: "decline"}, "Driver declined. Request returned to the queue.")}>Record decline</button>
            </div>
          </form>}
          <div className="flex flex-wrap gap-2">
            {offer.status === "accepted" && !offer.picked_up_at && <button className={btnGhost} disabled={busy}
              onClick={() => save(`/offers/${offer.offer_id}`, {action: "pickup"}, "Pickup recorded. Live tracking now estimates arrival at delivery.")}>Mark picked up</button>}
            {offer.status === "accepted" && offer.picked_up_at && <Badge tone="teal">In transit</Badge>}
            {offer.status === "accepted" && <button className={btnPrimary} disabled={busy}
              onClick={() => save(`/offers/${offer.offer_id}`, {action: "complete"}, "Dispatch marked complete.")}>Mark complete</button>}
            <button className={btnGhost} disabled={busy}
              onClick={() => save(`/offers/${offer.offer_id}`, {action: "cancel"}, "Assignment released.")}>Release {offer.status === "accepted" ? "assignment" : "reservation"}</button>
          </div>
        </li>)}</ul>
        {history.length > 0 && <details><summary className="cursor-pointer font-semibold">Recent offer history</summary>
          <ul className="mt-2 space-y-1 text-sm">{history.map(offer =>
            <li key={offer.offer_id}>{offer.reference} · {offer.driver_name} · {codeLabel(offer.status)}{offer.note && ` · ${offer.note}`}</li>)}</ul>
        </details>}
      </Card>

      <div className="grid gap-5 lg:grid-cols-2">
        <Card className="space-y-3">
          <h2 className="text-xl font-bold">Driver roster</h2>
          <p className="text-sm text-slate-600">To let a driver check in, enter their roster ID, name, confirmed vehicle and handling capabilities. Generate a private link for them to share a location and shift end.</p>
          {desk.vehicles.length === 0 && <p className="text-sm text-slate-600">The catalogue has no vehicles with current provider-confirmed specifications.</p>}
          {desk.drivers.length > 0 && <ul className="space-y-2 text-sm">{desk.drivers.map(entry =>
            <li key={entry.driver_id} className="flex flex-wrap items-center justify-between gap-2">
              <span>{entry.name} · {entry.driver_id} · {entry.available && entry.opted_in ? "Marked available" : "Offline"}</span>
              <button className={btnGhost} onClick={() => setDriver({...entry})} disabled={busy}>Edit</button>
            </li>)}</ul>}
          <form className="space-y-3" onSubmit={submitDriver} key={driver ? Object.values(driver).join("|") : "new"}>
            <fieldset disabled={busy} className="grid gap-3 sm:grid-cols-2">
              <Field label="Driver roster ID" name="driver_id" defaultValue={driver?.driver_id} readOnly={Boolean(driver)} />
              <Field label="Driver name" name="name" defaultValue={driver?.name} />
              <label className="text-sm sm:col-span-2">Assigned vehicle
                <select className={input} name="vehicle_id" required defaultValue={driver?.vehicle_id ?? ""}>
                  <option value="">Choose a confirmed vehicle</option>
                  {driver && !desk.vehicles.some(vehicle => vehicle.vehicle_id === driver.vehicle_id) &&
                    <option value={driver.vehicle_id}>{driver.vehicle_id} · no longer eligible</option>}
                  {desk.vehicles.map(vehicle => <option key={vehicle.vehicle_id} value={vehicle.vehicle_id}>
                    {vehicle.provider_name} · {codeLabel(vehicle.vehicle_category)} · {vehicle.vehicle_id}
                  </option>)}
                </select>
              </label>
              <Field label="Latitude" name="lat" type="number" defaultValue={driver?.lat} min={-90} max={90} step="any" />
              <Field label="Longitude" name="lon" type="number" defaultValue={driver?.lon} min={-180} max={180} step="any" />
              <Field label="Location captured at" name="location_at" type="datetime-local" defaultValue={dateInput(driver?.location_at)} />
              <Field label="Shift ends at" name="available_until" type="datetime-local" defaultValue={dateInput(driver?.available_until)} />
              <label className="text-sm sm:col-span-2">Confirmed handling capabilities
                <select className={input} name="capabilities" multiple defaultValue={driver?.capabilities ?? []}>
                  {caps.map(capability => <option key={capability.code} value={capability.code}>{capability.label ?? codeLabel(capability.code)}</option>)}
                </select>
              </label>
              <label className="flex items-start gap-2 text-sm"><input type="checkbox" name="opted_in" defaultChecked={driver?.opted_in} /> Driver opted in</label>
              <label className="flex items-start gap-2 text-sm"><input type="checkbox" name="available" defaultChecked={driver?.available} /> Available now</label>
            </fieldset>
            <button className={btnPrimary} disabled={busy || (!driver && desk.vehicles.length === 0)}>Save driver</button>
            <button type="submit" className={`${btnGhost} ml-2`} formNoValidate value="check-in"
              disabled={busy || desk.vehicles.length === 0}>Create check-in link</button>
            {driver && <button type="button" className={`${btnGhost} ml-2`} onClick={() => setDriver(undefined)} disabled={busy}>Add another driver</button>}
          </form>
          {createdLink && <label className="block text-sm">Private link for this driver
            <input className={input} value={createdLink} readOnly onFocus={event => event.currentTarget.select()} />
          </label>}
          {(desk.checkins?.length ?? 0) > 0 && <div><h3 className="font-semibold">Active check-in links</h3>
            <ul className="space-y-2 text-sm">{desk.checkins.map(link => <li key={link.driver_id} className="flex flex-wrap items-center justify-between gap-2">
              <span>{link.name} · Expires {clock.format(new Date(link.expires_at))}</span>
              <button className={btnGhost} disabled={busy} onClick={() => {
                setCreatedLink("");
                save(`/check-in-links/${encodeURIComponent(link.driver_id)}/revoke`, {}, "Check-in link revoked.");
              }}>Revoke link</button>
            </li>)}</ul>
          </div>}
        </Card>

        <Card className="space-y-3">
          <h2 id="prepare-shipment" className="scroll-mt-28 text-xl font-bold">Prepare shipment for dispatch</h2>
          <p className="text-sm text-slate-600">{desk.intercity_enabled ? "Use an accepted request on a supported route." :
            "Use a provider-accepted Chennai request."} Enter confirmed coordinates and times in your device’s time zone.</p>
          {desk.jobs.length > 0 && <ul className="space-y-2 text-sm">{desk.jobs.map(entry =>
            <li key={entry.reference} className="flex flex-wrap items-center justify-between gap-2">
              <span>{entry.reference} · Pickup {clock.format(new Date(entry.pickup_from))}</span>
              <button className={btnGhost} onClick={() => setJob({...entry})} disabled={busy}>Edit</button>
            </li>)}</ul>}
          <form className="space-y-3" onSubmit={submitJob} key={job ? Object.values(job).join("|") : queuedReference}>
            <fieldset disabled={busy} className="grid gap-3 sm:grid-cols-2">
              <Field label="Request reference" name="reference" defaultValue={job?.reference ?? queuedReference} readOnly={Boolean(job)} />
              <Field label="Pickup latitude" name="pickup_lat" type="number" defaultValue={job?.pickup_lat} min={-90} max={90} step="any" />
              <Field label="Pickup longitude" name="pickup_lon" type="number" defaultValue={job?.pickup_lon} min={-180} max={180} step="any" />
              <Field label="Delivery latitude" name="delivery_lat" type="number" defaultValue={job?.delivery_lat} min={-90} max={90} step="any" />
              <Field label="Delivery longitude" name="delivery_lon" type="number" defaultValue={job?.delivery_lon} min={-180} max={180} step="any" />
              <Field label="Pickup window starts" name="pickup_from" type="datetime-local" defaultValue={dateInput(job?.pickup_from)} />
              <Field label="Pickup window ends" name="pickup_by" type="datetime-local" defaultValue={dateInput(job?.pickup_by)} />
              <Field label="Delivery window starts" name="delivery_from" type="datetime-local" defaultValue={dateInput(job?.delivery_from)} />
              <Field label="Delivery window ends" name="delivery_by" type="datetime-local" defaultValue={dateInput(job?.delivery_by)} />
              <Field label="Loading minutes" name="loading_minutes" type="number" defaultValue={job?.loading_minutes} min={0} max={180} />
              <Field label="Unloading minutes" name="unloading_minutes" type="number" defaultValue={job?.unloading_minutes} min={0} max={180} />
            </fieldset>
            <button className={btnPrimary} disabled={busy}>Save shipment details</button>
            {job && <button type="button" className={`${btnGhost} ml-2`} onClick={() => setJob(undefined)} disabled={busy}>Prepare another request</button>}
          </form>
        </Card>
      </div>
    </>}
  </div>;
}

function Field({label, ...props}: React.ComponentProps<"input"> & {label: string}) {
  return <label className="min-w-0 text-sm">{label}<input className={`${input} mt-1`} required {...props} /></label>;
}
