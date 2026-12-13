"use client";

import Link from "next/link";
import {useEffect, useState} from "react";
import {Badge, btnGhost, btnPrimary, Card} from "../../../components/ui";
import TrackingMap, {trackingPinColors, type Point} from "../../../components/TrackingMap";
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
const pickupFrame = 13, loadedFrame = 17, endFrame = 36;
const stages = ["On the way to pickup", "At pickup", "In transit", "Delivered"];

function locationAlong(points: Point[], fraction: number): Point {
  const lengths = points.slice(1).map((point, i) =>
    Math.hypot(point.lat - points[i].lat, (point.lng - points[i].lng) * 0.974));
  let remaining = fraction * lengths.reduce((sum, length) => sum + length, 0);
  for (let i = 0; i < lengths.length; i++) {
    if (remaining <= lengths[i]) {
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
  const [frame, setFrame] = useState(0);
  const [playing, setPlaying] = useState(false);
  const done = frame === endFrame;
  useEffect(() => {
    if (!playing || done) return;
    const interval = window.setInterval(() => setFrame(value => Math.min(value + 1, endFrame)), 850);
    return () => window.clearInterval(interval);
  }, [playing, done]);

  const stage = done ? 3 : frame >= loadedFrame ? 2 : frame >= pickupFrame ? 1 : 0;
  const driver = done ? null : stage === 2 ? locationAlong(trip, (frame - loadedFrame) / (endFrame - loadedFrame))
    : stage === 1 ? pickup : locationAlong(approach, frame / pickupFrame);
  const remaining = stage === 0 ? 278 * (1 - frame / pickupFrame)
    : stage === 2 ? 540 * (1 - (frame - loadedFrame) / (endFrame - loadedFrame)) : 0;
  const eta = remaining >= 60 ? `About ${Math.ceil(remaining / 60)} min` : "Less than 1 min";

  return <div className="space-y-6">
    <header className="page-intro">
      <Link href={publicDemo ? "/" : "/requests"} className="text-link inline-block">{publicDemo ? "← CargoMatch home" : "← Track a request"}</Link>
      <h1 className="mt-3">Track your shipment</h1>
      <p>Run a sample trip from Guindy to Adyar to see what a customer would see after a driver accepts.</p>
    </header>

    <div className="grid gap-5 lg:grid-cols-[minmax(0,2fr)_minmax(300px,1fr)]">
      <section aria-labelledby="tracking-map-heading" className="overflow-hidden rounded-xl border border-slate-200 bg-white">
        <div className="flex flex-wrap items-center justify-between gap-2 p-4">
          <h2 id="tracking-map-heading" className="text-xl font-bold">Shipment map</h2>
          <Badge tone="teal">Sample trip · Chennai</Badge>
        </div>
        <TrackingMap origin={approach[0]} pickup={pickup} delivery={delivery} driver={driver} route={route} sample />
        <ul className="flex flex-wrap gap-x-5 gap-y-2 p-4 text-sm">
          {!done && <li><span className="tracking-legend" style={{backgroundColor: trackingPinColors.driver}} />Sample driver</li>}
          <li><span className="tracking-legend" style={{backgroundColor: trackingPinColors.pickup}} />Guindy pickup</li>
          <li><span className="tracking-legend" style={{backgroundColor: trackingPinColors.delivery}} />Adyar delivery</li>
        </ul>
      </section>

      <Card className="space-y-4">
        <div aria-live="polite">
          <h2 className="text-2xl font-bold">{stages[stage]}</h2>
          <p className="mt-1 text-sm text-slate-600">{done ? "The sample shipment has arrived in Adyar." : "Sample shipment · 1 package"}</p>
        </div>
        {stage !== 3 && <div className="rounded-lg bg-brand/5 p-4">
          <p className="text-sm font-medium text-brand">{stage === 2 ? "Estimated time to delivery" : "Estimated time to pickup"}</p>
          <p className="mt-1 text-2xl font-bold text-ink">{stage === 1 ? "Driver has arrived" : eta}</p>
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
        <p className="text-sm text-slate-600">This demo uses public Chennai roads and simulated movement.</p>
      </Card>
    </div>
  </div>;
}
