"use client";

import {useEffect, useMemo, useRef, useState} from "react";
import {ApiError, getShipmentTracking, type ShipmentTracking} from "../lib/api/client";
import {Badge, Card} from "./ui";
import TrackingMap, {type Point} from "./TrackingMap";

function LiveMap({driver, pickup, delivery}: {driver: Point; pickup: Point; delivery: Point}) {
  const origin = useRef(driver);
  const pickupPoint = useMemo(() => ({lat: pickup.lat, lng: pickup.lng}), [pickup.lat, pickup.lng]);
  const deliveryPoint = useMemo(() => ({lat: delivery.lat, lng: delivery.lng}), [delivery.lat, delivery.lng]);
  return <TrackingMap origin={origin.current} pickup={pickupPoint} delivery={deliveryPoint} driver={driver} />;
}

const updatedTime = new Intl.DateTimeFormat(undefined, {hour: "numeric", minute: "2-digit", second: "2-digit"});

export default function ShipmentLiveTracking({reference}: {reference: string}) {
  const [trip, setTrip] = useState<ShipmentTracking | null>(null);
  const [connectionLost, setConnectionLost] = useState(false);

  useEffect(() => {
    let disposed = false;
    let timer: number;
    async function refresh() {
      let watch = true;
      try {
        const latest = await getShipmentTracking(reference);
        if (disposed) return;
        setTrip(latest);
        setConnectionLost(false);
        watch = latest.stage !== "delivered";
      } catch (error) {
        if (disposed) return;
        if (error instanceof ApiError && [401, 404].includes(error.status)) {
          setTrip(null);
          watch = false;
        } else {
          setTrip(previous => previous && {stage: previous.stage});
          setConnectionLost(true);
        }
      } finally {
        if (!disposed && watch) timer = window.setTimeout(refresh, 10000);
      }
    }
    void refresh();
    return () => {disposed = true; window.clearTimeout(timer);};
  }, [reference]);

  useEffect(() => {
    if (!trip?.location_at) return;
    const expiration = Date.parse(trip.location_at) + 60000;
    const timer = window.setTimeout(() => setTrip({stage: trip.stage}), Math.max(0, expiration - Date.now()));
    return () => window.clearTimeout(timer);
  }, [trip]);

  if (!trip || trip.stage === "unavailable") return null;
  if (trip.stage === "delivered") return <Card>
    <div className="flex flex-wrap items-center gap-2"><h2 className="text-xl font-bold">Shipment delivered</h2><Badge tone="green">Delivered</Badge></div>
  </Card>;

  const live = trip.driver && trip.pickup && trip.delivery && trip.location_at;
  const stop = trip.stage === "pickup" ? "pickup" : "delivery";
  const eta = trip.eta_seconds == null ? "Temporarily unavailable"
    : trip.eta_seconds < 60 ? "Less than 1 min" : `About ${Math.ceil(trip.eta_seconds / 60)} min`;
  return <Card className="space-y-3">
    <div className="flex flex-wrap items-center justify-between gap-2">
      <h2 className="text-xl font-bold">{stop === "pickup" ? "On the way to pickup" : "Out for delivery"}</h2>
      <Badge tone={live ? "green" : "slate"}>{live ? "Live location" : "Location unavailable"}</Badge>
    </div>
    {trip.driver && trip.pickup && trip.delivery && trip.location_at
      ? <>
        <dl><dt className="text-sm text-slate-600">Estimated drive time to {stop}</dt><dd className="text-2xl font-bold" aria-live="polite">{eta}</dd></dl>
        <LiveMap driver={trip.driver} pickup={trip.pickup} delivery={trip.delivery} />
        <p className="text-xs text-slate-600">Last phone update {updatedTime.format(new Date(trip.location_at))}. {trip.traffic_aware
          ? "Traffic-aware estimate from Google Maps." : "Road estimates use typical driving speeds."}</p>
      </>
      : <p className="text-sm text-slate-600" role="status">{connectionLost
        ? "Could not refresh tracking. CargoMatch will try again shortly."
        : "A fresh phone location is needed to show the driver and arrival estimate."}</p>}
  </Card>;
}
