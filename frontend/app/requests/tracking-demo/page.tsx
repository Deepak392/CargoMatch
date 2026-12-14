"use client";

import Link from "next/link";
import {useEffect, useState} from "react";
import {Badge, btnGhost, btnPrimary, Card} from "../../../components/ui";
import TrackingMap, {trackingPinColors, type Point} from "../../../components/TrackingMap";
import TrackingQuoteForm from "../../../components/TrackingQuoteForm";
import type {TrackingDemoEstimate} from "../../../lib/api/client";
import {publicDemo} from "../../../lib/publicDemo";

// Sample geometry and travel times from the local Chennai OSRM road graph.
const approach = [
  [80.201134, 13.004293], [80.200762, 13.002761], [80.200461, 13.002157], [80.200478, 13.000336],
  [80.201927, 13.00028], [80.203122, 13.000088], [80.203956, 13.000759], [80.20537, 13.001591],
  [80.206178, 13.002204], [80.207277, 13.003199], [80.208102, 13.003679], [80.208522, 13.004045],
  [80.209452, 13.006085], [80.209256, 13.005403], [80.208622, 13.004009], [80.208686, 13.003771],
  [80.209724, 13.00355], [80.211946, 13.003797], [80.212153, 13.004451], [80.212923, 13.005848],
  [80.212701, 13.006729], [80.212828, 13.007573], [80.213141, 13.008041],
].map(([lng, lat]) => ({lat, lng}));
const trip = [
  [80.213141, 13.008041], [80.215951, 13.01052], [80.221495, 13.012437], [80.225374, 13.015497],
  [80.226005, 13.015016], [80.22807, 13.00975], [80.228609, 13.009194], [80.241335, 13.006678],
  [80.250442, 13.006849], [80.252875, 13.006575], [80.253127, 13.004727], [80.257097, 13.004797],
  [80.257423, 13.006295],
].map(([lng, lat]) => ({lat, lng}));
const pickup = trip[0], delivery = trip[trip.length - 1];
const route = {approach, delivery: trip};
const endFrame = 36;
const stages = ["On the way to pickup", "At pickup", "In transit", "Delivered"];
const inr = new Intl.NumberFormat("en-IN", {style: "currency", currency: "INR", maximumFractionDigits: 0});

function etaLabel(seconds: number) {
  if (seconds === 0) return "At pickup";
  if (seconds < 60) return "Less than 1 min";
  const minutes = Math.ceil(seconds / 60);
  const hours = Math.floor(minutes / 60);
  if (!hours) return `About ${minutes} min`;
  const remainder = minutes % 60;
  return `About ${hours} hr${remainder ? ` ${remainder} min` : ""}`;
}

function locationAlong(points: Point[], fraction: number): Point {
  const lengths = points.slice(1).map((point, i) =>
    Math.hypot(point.lat - points[i].lat, (point.lng - points[i].lng) * 0.974));
  let remaining = fraction * lengths.reduce((sum, length) => sum + length, 0);
  for (let i = 0; i < lengths.length; i++) {
    if (lengths[i] > 0 && remaining <= lengths[i]) {
      const progress = remaining / lengths[i];
      return {
        lat: points[i].lat + (points[i + 1].lat - points[i].lat) * progress,
        lng: points[i].lng + (points[i + 1].lng - points[i].lng) * progress,
      };
    }
    remaining -= lengths[i];
  }
  return points[points.length - 1];
}

export default function TrackingDemo() {
  const [quote, setQuote] = useState<{estimate: TrackingDemoEstimate; version: number} | null>(null);

  return <div className="space-y-6">
    <header className="page-intro">
      <Link href={publicDemo ? "/" : "/requests"} className="text-link inline-block">{publicDemo ? "← CargoMatch home" : "← Track a request"}</Link>
      <h1 className="mt-3">Track your shipment</h1>
      <p>Estimate a local or intercity trip between Chennai and Bengaluru, or play the Guindy-to-Adyar sample.</p>
    </header>
    <TrackingQuoteForm onEstimate={estimate => setQuote(previous => ({estimate, version: (previous?.version ?? 0) + 1}))} />
    <TripPlayback key={quote?.version ?? 0} estimate={quote?.estimate} />
  </div>;
}

function TripPlayback({estimate}: {estimate?: TrackingDemoEstimate}) {
  const [frame, setFrame] = useState(0);
  const [playing, setPlaying] = useState(false);
  const tripRoute = estimate?.route ?? route;
  const start = estimate?.driver.point ?? approach[0];
  const pickupPoint = estimate?.pickup.point ?? pickup;
  const deliveryPoint = estimate?.dropoff.point ?? delivery;
  const pickupName = estimate?.pickup.name ?? "Guindy";
  const deliveryName = estimate?.dropoff.name ?? "Adyar";
  const intercity = estimate && estimate.pickup.city !== estimate.dropoff.city;
  const pickupLabel = intercity ? `${pickupName}, ${estimate.pickup.city}` : pickupName;
  const deliveryLabel = intercity ? `${deliveryName}, ${estimate.dropoff.city}` : deliveryName;
  const pickupSeconds = estimate?.pickup_seconds ?? 278;
  const deliverySeconds = estimate?.delivery_seconds ?? 540;
  const pickupFrame = !estimate ? 13 : pickupSeconds === 0 ? 0 :
    Math.max(4, Math.min(27, Math.round(32 * pickupSeconds / (pickupSeconds + deliverySeconds))));
  const loadedFrame = pickupFrame + 4;
  const done = frame === endFrame;
  useEffect(() => {
    if (!playing || done) return;
    const interval = window.setInterval(() => setFrame(value => Math.min(value + 1, endFrame)), 850);
    return () => window.clearInterval(interval);
  }, [playing, done]);

  const stage = done ? 3 : frame >= loadedFrame ? 2 : frame >= pickupFrame ? 1 : 0;
  const driver = done ? null : stage === 2 ? locationAlong(tripRoute.delivery, (frame - loadedFrame) / (endFrame - loadedFrame))
    : stage === 1 ? pickupPoint : locationAlong(tripRoute.approach, frame / pickupFrame);
  const remaining = stage === 0 ? pickupSeconds * (1 - frame / pickupFrame)
    : stage === 2 ? deliverySeconds * (1 - (frame - loadedFrame) / (endFrame - loadedFrame)) : 0;

  return <div className="grid gap-5 lg:grid-cols-[minmax(0,2fr)_minmax(300px,1fr)]">
      <section aria-labelledby="tracking-map-heading" className="overflow-hidden rounded-xl border border-slate-200 bg-white">
        <div className="flex flex-wrap items-center justify-between gap-2 p-4">
          <h2 id="tracking-map-heading" className="text-xl font-bold">Shipment map</h2>
          <Badge tone="teal">{estimate ? `${pickupLabel} → ${deliveryLabel}` : "Sample trip · Chennai"}</Badge>
        </div>
        <div className="relative">
          <TrackingMap origin={start} pickup={pickupPoint} delivery={deliveryPoint} driver={driver} route={tripRoute}
            routeLabel={`Sample road route · ${pickupLabel} to ${deliveryLabel}`} sample />
          {estimate && <div className="pointer-events-none absolute right-3 top-3 z-10 rounded-lg bg-white px-3 py-2 shadow-sm ring-1 ring-slate-200">
            <p className="text-xs font-medium text-slate-600">{["Pickup ETA", "Loading at pickup", "Drop-off ETA", "Trip status"][stage]}</p>
            <p className="text-sm font-bold text-ink">{stage === 1 ? `${estimate.loading_minutes} min allowance` : done ? "Delivered" : etaLabel(remaining)}</p>
          </div>}
        </div>
        <ul className="flex flex-wrap gap-x-5 gap-y-2 p-4 text-sm">
          {!done && <li><span className="tracking-legend" style={{backgroundColor: trackingPinColors.driver}} />Sample driver</li>}
          <li><span className="tracking-legend" style={{backgroundColor: trackingPinColors.pickup}} />{pickupName} pickup</li>
          <li><span className="tracking-legend" style={{backgroundColor: trackingPinColors.delivery}} />{deliveryName} delivery</li>
        </ul>
      </section>

      <Card className="space-y-4">
        {estimate && <FareEstimate estimate={estimate} />}
        <div aria-live="polite">
          <h2 className="text-2xl font-bold">{stages[stage]}</h2>
          <p className="mt-1 text-sm text-slate-600">{done ? `The sample shipment has arrived in ${deliveryName}.` : "Sample shipment · 1 package"}</p>
        </div>
        {stage !== 3 && <div className="rounded-lg bg-brand/5 p-4">
          <p className="text-sm font-medium text-brand">{stage === 2 ? "Estimated time to delivery" : "Estimated time to pickup"}</p>
          <p className="mt-1 text-2xl font-bold text-ink">{stage === 1 ? "Driver has arrived" : etaLabel(remaining)}</p>
        </div>}
        <ol aria-label="Shipment progress" className="space-y-2">
          {stages.map((label, index) => <li key={label} aria-current={stage === index ? "step" : undefined}
            className={`flex items-center gap-2 text-sm ${stage === index ? "font-semibold text-brand" : "text-slate-600"}`}>
            <span className={`grid h-6 w-6 place-items-center rounded-full ${index <= stage ? "bg-brand/10 text-brand" : "bg-slate-100"}`}
              aria-hidden="true">{index < stage ? "✓" : index + 1}</span>
            {label}
          </li>)}
        </ol>
        <div className="flex flex-wrap gap-2">
          <button className={btnPrimary} onClick={() => {
            if (done) { setFrame(0); setPlaying(true); }
            else setPlaying(value => !value);
          }}>{done ? "Replay demo" : playing ? "Pause demo" : frame ? "Resume demo" : "Start demo"}</button>
          {frame > 0 && !done && <button className={btnGhost} onClick={() => {setPlaying(false); setFrame(0);}}>Reset</button>}
        </div>
        <p className="text-sm text-slate-600">This demo uses public road data and simulated movement.</p>
      </Card>
  </div>;
}

function FareEstimate({estimate}: {estimate: TrackingDemoEstimate}) {
  const {price} = estimate;
  const totalSeconds = estimate.pickup_seconds + estimate.loading_minutes * 60 + estimate.delivery_seconds;
  const items = [
    {label: "Base fare", amount: price.base},
    {label: `Road distance (${(estimate.delivery_meters / 1000).toFixed(1)} km × ${inr.format(price.per_km)}/km)`, amount: price.distance},
    {label: `Driving time (${inr.format(price.per_driving_minute)}/min)`, amount: price.drive_time},
  ];
  if (price.protective_handling) items.push({label: "Protective packing", amount: price.protective_handling});

  return <section aria-labelledby="tracking-estimate-title" className="space-y-3 border-b border-slate-200 pb-4">
    <div className="flex flex-wrap items-baseline justify-between gap-2">
      <h2 id="tracking-estimate-title" className="text-xl font-bold">Trip estimate</h2>
      <strong className="text-2xl text-ink">{inr.format(price.total)}</strong>
    </div>
    <p className="text-sm text-slate-600">Matched a demo driver based in {estimate.driver.base} using pickup drive times from {estimate.driver.candidate_count} demo drivers.</p>
    <dl className="grid gap-1 text-sm">
      <div className="flex justify-between gap-3"><dt>Pickup ETA</dt><dd className="font-medium">{etaLabel(estimate.pickup_seconds)}</dd></div>
      <div className="flex justify-between gap-3"><dt>Loading allowance</dt><dd>{estimate.loading_minutes} min</dd></div>
      <div className="flex justify-between gap-3"><dt>Drop-off ETA from now</dt><dd className="font-medium">{etaLabel(totalSeconds)}</dd></div>
    </dl>
    <dl className="grid gap-1 border-t border-slate-200 pt-3 text-sm">
      {items.map(({label, amount}) => <div key={label} className="flex justify-between gap-3"><dt>{label}</dt><dd>{inr.format(amount)}</dd></div>)}
    </dl>
    <p className="text-xs text-slate-600">Illustrative fare before tolls and taxes. ETAs use typical road speeds.</p>
  </section>;
}
