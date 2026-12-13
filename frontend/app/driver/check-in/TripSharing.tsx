"use client";

import {useEffect, useState} from "react";
import {btnGhost, btnPrimary, Card} from "../../../components/ui";
import {ApiError, driverCheckIn} from "../../../lib/api/client";

function readFix() {
  return new Promise<GeolocationPosition>((resolve, reject) =>
    navigator.geolocation.getCurrentPosition(resolve, reject, {enableHighAccuracy: true, maximumAge: 0, timeout: 12000}))
    .then(({coords, timestamp}) => {
      if (coords.accuracy > 300) throw new Error("Waiting for a more precise phone location.");
      return {lat: coords.latitude, lon: coords.longitude, accuracy_m: coords.accuracy,
        location_at: new Date(timestamp).toISOString()};
    });
}

export default function TripSharing({token, offerId, endingCheckIn, trafficEta}: {
  token: string; offerId: string; endingCheckIn: boolean; trafficEta?: boolean;
}) {
  const [session, setSession] = useState<string | null>(null);
  const [sending, setSending] = useState(false);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const [trafficConsent, setTrafficConsent] = useState(false);

  useEffect(() => {
    if (!session || !sending || endingCheckIn) return;
    let disposed = false;
    let timer: number;
    async function publish() {
      try {
        if (document.visibilityState === "visible") {
          const fix = await readFix();
          if (disposed || document.visibilityState !== "visible") return;
          await driverCheckIn<void>(token, "/tracking/update", {...fix, offer_id: offerId, session_id: session});
          if (!disposed) setNotice("");
        }
      } catch (error) {
        if (!disposed && error instanceof ApiError && [401, 409].includes(error.status)) {
          setSession(null);
          setSending(false);
          setNotice(error.message);
          return;
        }
        if (!disposed) setNotice("Waiting for a fresh location. Keep this page open and check your location permission and connection.");
      } finally {
        if (!disposed) timer = window.setTimeout(publish, 10000);
      }
    }
    timer = window.setTimeout(publish, 10000);
    return () => {disposed = true; window.clearTimeout(timer);};
  }, [token, offerId, session, sending, endingCheckIn]);

  async function start() {
    if (!window.isSecureContext || !navigator.geolocation) {
      setNotice("Open the secure driver link on a phone with location access.");
      return;
    }
    setBusy(true);
    setNotice("");
    try {
      const fix = await readFix();
      const result = await driverCheckIn<{session_id: string}>(token, "/tracking/start", {
        ...fix, offer_id: offerId, ...(trafficConsent ? {traffic_opt_in: true} : {}),
      });
      setSession(result.session_id);
      setSending(true);
    } catch (error) {
      setNotice(error instanceof ApiError ? error.message : "Could not get a precise phone location. Check your location permission and try again.");
    } finally {setBusy(false);}
  }

  async function stop() {
    setSending(false);
    setBusy(true);
    setNotice("");
    try {
      await driverCheckIn<void>(token, "/tracking/stop", {offer_id: offerId, session_id: session});
      setSession(null);
      setNotice("Trip sharing stopped.");
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) {
        setSession(null);
        setNotice("Trip sharing ended.");
      } else {
        setNotice("This page stopped sending locations. Retry to clear the customer’s last location immediately.");
      }
    } finally {setBusy(false);}
  }

  return <Card className="space-y-3">
    <h2 className="text-xl font-bold">Live trip sharing</h2>
    <p className="text-sm text-slate-600">Share your phone location with the customer for this accepted shipment. Keep this page visible while sharing.</p>
    {trafficEta && !session && <label className="flex items-start gap-2 text-sm"><input type="checkbox"
      checked={trafficConsent} disabled={busy} onChange={event => setTrafficConsent(event.target.checked)} />
      Allow CargoMatch to send my location and next stop to Google Maps for traffic-aware estimates.</label>}
    {session
      ? <button className={btnGhost} disabled={busy || endingCheckIn} onClick={stop}>Stop trip sharing</button>
      : <button className={btnPrimary} disabled={busy || endingCheckIn} onClick={start}>Share trip location</button>}
    {(notice || sending) && <p className="text-sm" role="status">{notice || "Sharing live location for this shipment."}</p>}
  </Card>;
}
