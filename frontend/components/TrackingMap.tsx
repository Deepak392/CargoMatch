"use client";

import {useCallback, useEffect, useRef, useState} from "react";
import type {CircleMarker, Map as LeafletMap} from "leaflet";
import "leaflet/dist/leaflet.css";

export type Point = {lat: number; lng: number};
type MapProps = {origin: Point; pickup: Point; delivery: Point; driver: Point | null; sample?: boolean};
const apiKey = process.env.NEXT_PUBLIC_GOOGLE_MAPS_API_KEY;
const mapId = process.env.NEXT_PUBLIC_GOOGLE_MAPS_MAP_ID || "DEMO_MAP_ID";
export const trackingPinColors = {driver: "#1d4ed8", pickup: "#18714f", delivery: "#a34c10"};
let googleLoading: Promise<void> | undefined;

function loadGoogle(key: string) {
  if (typeof window.google?.maps?.importLibrary === "function") return Promise.resolve();
  return googleLoading ??= new Promise<void>((resolve, reject) => {
    const script = document.createElement("script");
    const callback = "cargoTrackingMapsReady";
    const loaderWindow = window as Window & Partial<Record<typeof callback, () => void>>;
    const timer = window.setTimeout(() => finish(new Error("Google Maps timed out")), 10000);
    function finish(error?: Error) {
      window.clearTimeout(timer);
      delete loaderWindow[callback];
      if (error) { script.remove(); googleLoading = undefined; reject(error); }
      else resolve();
    }
    loaderWindow[callback] = () => finish();
    script.src = `https://maps.googleapis.com/maps/api/js?${new URLSearchParams({key, callback, loading: "async", v: "quarterly"})}`;
    script.async = true;
    script.onerror = () => finish(new Error("Google Maps could not load"));
    document.head.append(script);
  });
}

function GoogleMap({origin, pickup, delivery, driver, sample, keyValue, fallback}: MapProps & {keyValue: string; fallback: () => void}) {
  const host = useRef<HTMLDivElement>(null);
  const marker = useRef<google.maps.marker.AdvancedMarkerElement | null>(null);
  const instance = useRef<google.maps.Map | null>(null);
  const current = useRef(driver);
  useEffect(() => {
    current.current = driver;
    if (marker.current) {
      marker.current.position = driver;
      marker.current.map = driver ? instance.current : null;
    }
  }, [driver]);
  useEffect(() => {
    let disposed = false;
    const authWindow = window as Window & {gm_authFailure?: () => void};
    const previousFailure = authWindow.gm_authFailure;
    authWindow.gm_authFailure = () => { if (!disposed) fallback(); };
    void (async () => {
      await loadGoogle(keyValue);
      const {Map} = await google.maps.importLibrary("maps") as google.maps.MapsLibrary;
      const {AdvancedMarkerElement} = await google.maps.importLibrary("marker") as google.maps.MarkerLibrary;
      if (!host.current || disposed) return;
      const map = new Map(host.current, {center: pickup, zoom: 13, mapId,
        streetViewControl: false, mapTypeControl: false, fullscreenControl: false, gestureHandling: "cooperative"});
      const bounds = new google.maps.LatLngBounds();
      [origin, pickup, delivery].forEach(point => bounds.extend(point));
      map.fitBounds(bounds, 58);
      const add = (position: Point | null, title: string, colour: string) => {
        const content = document.createElement("div");
        content.className = "tracking-map-pin";
        content.style.backgroundColor = colour;
        return new AdvancedMarkerElement({map: position ? map : null, position, title, content});
      };
      add(pickup, "Pickup", trackingPinColors.pickup);
      add(delivery, "Delivery", trackingPinColors.delivery);
      instance.current = map;
      marker.current = add(current.current, sample ? "Sample driver" : "Driver", trackingPinColors.driver);
    })().catch(() => { if (!disposed) fallback(); });
    return () => {
      disposed = true;
      authWindow.gm_authFailure = previousFailure;
      marker.current = null;
      instance.current = null;
    };
  }, [keyValue, origin, pickup, delivery, sample, fallback]);
  return <div ref={host} className="tracking-demo-map" aria-label={sample ? "Google map of the sample shipment" : "Google map of your shipment"} />;
}

function StreetMap({origin, pickup, delivery, driver, sample}: MapProps) {
  const host = useRef<HTMLDivElement>(null);
  const map = useRef<LeafletMap | null>(null);
  const marker = useRef<CircleMarker | null>(null);
  const current = useRef(driver);
  const [unavailable, setUnavailable] = useState(false);
  useEffect(() => {
    current.current = driver;
    if (!map.current || !marker.current) return;
    if (driver) {
      marker.current.setLatLng(driver);
      marker.current.addTo(map.current).bringToFront();
    } else marker.current.remove();
  }, [driver]);
  useEffect(() => {
    let disposed = false;
    void import("leaflet").then(L => {
      if (!host.current || disposed) return;
      const instance = L.map(host.current, {scrollWheelZoom: false});
      map.current = instance;
      const tiles = L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
        attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>',
        maxZoom: 19,
      }).addTo(instance);
      tiles.on("tileerror", () => { if (!disposed) setUnavailable(true); });
      instance.fitBounds(L.latLngBounds([origin, pickup, delivery]), {padding: [48, 48], maxZoom: 15});
      const pin = (point: Point, color: string, label: string) =>
        L.circleMarker(point, {radius: 9, color: "#fff", weight: 2, fillColor: color, fillOpacity: 1}).bindTooltip(label);
      pin(pickup, trackingPinColors.pickup, "Pickup").addTo(instance);
      pin(delivery, trackingPinColors.delivery, "Delivery").addTo(instance);
      marker.current = pin(current.current ?? origin, trackingPinColors.driver, sample ? "Sample driver" : "Driver");
      if (current.current) marker.current.addTo(instance).bringToFront();
    }).catch(() => { if (!disposed) setUnavailable(true); });
    return () => {
      disposed = true;
      map.current?.remove();
      map.current = null;
      marker.current = null;
    };
  }, [origin, pickup, delivery, sample]);
  return <>
    <div ref={host} className="tracking-demo-map" aria-label={sample ? "OpenStreetMap of the sample shipment" : "OpenStreetMap of your shipment"} />
    {unavailable && <p className="px-4 pt-2 text-sm text-slate-600" role="status">Some map tiles could not load. You can still follow the estimates and trip status.</p>}
  </>;
}

export default function TrackingMap(props: MapProps) {
  const [useStreetMap, setUseStreetMap] = useState(() => !apiKey);
  const fallback = useCallback(() => setUseStreetMap(true), []);
  return <>
    {!useStreetMap && apiKey ? <GoogleMap {...props} keyValue={apiKey} fallback={fallback} /> : <StreetMap {...props} />}
    <p className="px-4 pt-2 text-xs text-slate-600">Map data {useStreetMap ? "OpenStreetMap" : "Google Maps"}</p>
  </>;
}
