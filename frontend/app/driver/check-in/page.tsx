"use client";

import {useEffect, useState, type FormEvent} from "react";
import {btnGhost, btnPrimary, Card, input, Loading} from "../../../components/ui";
import {ApiError, driverCheckIn, type DriverCheckIn} from "../../../lib/api/client";
import TripSharing from "./TripSharing";

const dateFormat = new Intl.DateTimeFormat(undefined, {dateStyle: "medium", timeStyle: "short"});

function localInput(iso: string) {
  const date = new Date(iso);
  return new Date(date.getTime() - date.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
}

export default function DriverCheckInPage() {
  const [token, setToken] = useState("");
  const [driver, setDriver] = useState<DriverCheckIn | null>(null);
  const [shift, setShift] = useState("");
  const [consent, setConsent] = useState(false);
  const [error, setError] = useState("");
  const [status, setStatus] = useState("");
  const [busy, setBusy] = useState(false);
  const [closed, setClosed] = useState(false);
  const [practice, setPractice] = useState(false);

  useEffect(() => {
    const secret = window.location.hash.slice(1);
    if (new URLSearchParams(window.location.search).get("practice") === "1") {
      const name = new URLSearchParams(secret).get("name")?.trim().slice(0, 100) || "Practice driver";
      const expiresAt = new Date(Date.now() + 12 * 60 * 60 * 1000).toISOString();
      setPractice(true);
      setDriver({name, provider: "Sample vehicle", expires_at: expiresAt, available_until: null});
      setShift(localInput(new Date(Date.now() + 60 * 60 * 1000).toISOString()));
      return;
    }
    if (!/^[A-Za-z0-9_-]{43}$/.test(secret)) {
      setError("Open the private link from your CargoMatch coordinator.");
      return;
    }
    let ignore = false;
    setToken(secret);
    driverCheckIn<DriverCheckIn>(secret).then(result => {
      if (ignore) return;
      setDriver(result);
      const suggested = new Date(Math.min(Date.parse(result.expires_at), Date.now() + 2 * 60 * 60 * 1000)).toISOString();
      setShift(localInput(result.available_until ?? suggested));
    }).catch(reason => {
      if (!ignore) setError(reason instanceof ApiError ? reason.message : "Unable to open this check-in link.");
    });
    return () => {ignore = true;};
  }, []);

  const checkedIn = Boolean(driver?.available_until);
  useEffect(() => {
    if (!token || !checkedIn || busy) return;
    let disposed = false;
    let timer: number;
    async function refreshAssignment() {
      try {
        const result = await driverCheckIn<DriverCheckIn>(token);
        if (!disposed) setDriver(result);
      } catch (reason) {
        if (!disposed && reason instanceof ApiError && [401, 409].includes(reason.status)) {
          setDriver(null);
          setError(reason.message);
        }
      } finally {
        if (!disposed) timer = window.setTimeout(refreshAssignment, 10000);
      }
    }
    timer = window.setTimeout(refreshAssignment, 10000);
    return () => {disposed = true; window.clearTimeout(timer);};
  }, [token, checkedIn, busy]);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!consent || !driver || !shift) return;
    setError("");
    setStatus("");
    const shiftEnd = new Date(shift);
    if (practice && !(shiftEnd.getTime() > Date.now())) {
      setError("Choose a shift end later than now.");
      return;
    }
    if (!window.isSecureContext || !navigator.geolocation) {
      setError("Location access requires a secure browser connection. Ask your coordinator for an HTTPS link.");
      return;
    }
    setBusy(true);
    try {
      const position = await new Promise<GeolocationPosition>((resolve, reject) =>
        navigator.geolocation.getCurrentPosition(resolve, reject, {enableHighAccuracy: true, maximumAge: 0, timeout: 15000}));
      const {latitude, longitude, accuracy} = position.coords;
      if (accuracy > 300) {
        setError("Your device could not get a precise location. Move to a clearer area and try again.");
        return;
      }
      if (practice) {
        setDriver({...driver, available_until: shiftEnd.toISOString()});
        setStatus("Practice check-in complete. Your phone provided a location and it stayed on this device.");
        return;
      }
      const result = await driverCheckIn<DriverCheckIn>(token, "", {
        lat: latitude, lon: longitude, accuracy_m: accuracy, location_at: new Date(position.timestamp).toISOString(),
        available_until: shiftEnd.toISOString(), opted_in: true,
      });
      setDriver(result);
      setStatus("Checked in. Share a fresh location when you move or every 10 minutes while waiting for a dispatch.");
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : "Location could not be shared. Check your browser permissions and try again.");
    } finally {setBusy(false);}
  }

  async function stop() {
    setError("");
    setStatus("");
    setBusy(true);
    try {
      if (!practice) await driverCheckIn<void>(token, "/stop", {});
      setDriver(null);
      setToken("");
      setClosed(true);
      if (!practice) window.history.replaceState(null, "", window.location.pathname);
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : "Unable to end check-in. Try again.");
    } finally {setBusy(false);}
  }

  async function respondToOffer(action: "accept" | "decline") {
    const offer = driver?.pending_offer;
    if (!offer || busy) return;
    setBusy(true);
    setError("");
    setStatus("");
    try {
      setDriver(await driverCheckIn<DriverCheckIn>(token, "/offers/" + encodeURIComponent(offer.offer_id), {action}));
      setStatus(action === "accept" ? "Assignment accepted. You can now share your trip location." : "Offer declined.");
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : "Unable to respond. Ask your coordinator to check the offer.");
    } finally {setBusy(false);}
  }

  return <div className="mx-auto max-w-2xl space-y-5">
    <header className="page-intro">
      <h1>{practice ? "Practice driver check-in" : "Driver check-in"}</h1>
      <p>{practice ? "Try the check-in steps on your phone. Your location stays on this device." : "Send your current location and shift end to your CargoMatch dispatch coordinator."}</p>
    </header>
    {error && <p className="cm-notice" data-tone="red" role="alert">{error}</p>}
    {closed && <p className="cm-notice" data-tone="green" role="status">{practice ? "Practice check-in ended. You can close this page." : "Check-in ended. Ask your coordinator for a new link before your next shift."}</p>}
    {!driver && !closed && !error && <Loading label="Checking your link…" />}
    {driver && <Card className="space-y-4">
      <div>
        <h2 className="text-xl font-bold">{driver.name}</h2>
        {practice
          ? <p className="text-sm text-slate-600">Sample vehicle · Enclosed cargo van · 500 kg payload · 180 × 120 × 110 cm cargo space</p>
          : <p className="text-sm text-slate-600">{driver.provider} · Link expires {dateFormat.format(new Date(driver.expires_at))}</p>}
        {driver.available_until && <p className="mt-1 text-sm">{practice ? "Practice shift ends at" : "Shift end on record"} {dateFormat.format(new Date(driver.available_until))}</p>}
      </div>
      <form onSubmit={submit} className="space-y-3">
        <label className="block text-sm font-medium">
          Shift ends at
          <input type="datetime-local" className={`${input} mt-1`} required value={shift} max={localInput(driver.expires_at)}
            onChange={event => setShift(event.target.value)} disabled={busy} />
        </label>
        <label className="flex items-start gap-2 text-sm"><input type="checkbox" checked={consent} disabled={busy}
          onChange={event => setConsent(event.target.checked)} />
          {practice ? "I allow this page to read my location once for this practice check-in." : "I agree to share this location and my availability with CargoMatch for dispatch."}</label>
        <p className="text-sm text-slate-600">Check-in sends one location reading. Trip sharing can be started here after the coordinator records your acceptance.</p>
        <div className="flex flex-wrap gap-2">
          <button className={btnPrimary} disabled={busy || !consent}>{busy ? "Working…" : practice ? "Test location and check in" : "Share location and check in"}</button>
          {driver.available_until && <button type="button" className={btnGhost} onClick={stop} disabled={busy}>End check-in</button>}
        </div>
      </form>
      {status && <p className="cm-notice" data-tone="green" role="status">{status}</p>}
    </Card>}
    {driver?.pending_offer && <Card className="space-y-3">
      <h2 className="text-xl font-bold">New shipment offer</h2>
      <p role="status">{driver.pending_offer.reference} · Pickup {dateFormat.format(new Date(driver.pending_offer.plan.pickup_at))}</p>
      <p className="text-sm text-slate-600">Respond by {dateFormat.format(new Date(driver.pending_offer.expires_at))}.</p>
      <div className="flex flex-wrap gap-2">
        <button className={btnPrimary} disabled={busy} onClick={() => void respondToOffer("accept")}>Accept offer</button>
        <button className={btnGhost} disabled={busy} onClick={() => void respondToOffer("decline")}>Decline offer</button>
      </div>
    </Card>}
    {driver?.tracking_offer_id && <TripSharing key={driver.tracking_offer_id} token={token}
      offerId={driver.tracking_offer_id} endingCheckIn={busy} trafficEta={driver.traffic_eta_available} />}
  </div>;
}
