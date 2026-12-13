"use client";

import {useEffect, useRef, useState} from "react";
import {getPushSettings, updatePushSubscription} from "../lib/api/client";
import {btnGhost} from "./ui";

function decodeKey(key: string) {
  return Uint8Array.from(atob(key.replace(/-/g, "+").replace(/_/g, "/")), character => character.charCodeAt(0));
}

async function fingerprint(endpoint: string) {
  const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(endpoint));
  return Array.from(new Uint8Array(digest), byte => byte.toString(16).padStart(2, "0")).join("");
}

export default function BrowserNotifications() {
  const registration = useRef<ServiceWorkerRegistration | null>(null);
  const [publicKey, setPublicKey] = useState<string | null>(null);
  const [active, setActive] = useState(false);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("Checking browser notifications…");

  useEffect(() => {
    let current = true;
    async function prepare() {
      const appleMobile = /iPhone|iPad|iPod/.test(navigator.userAgent)
        || (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
      const standalone = window.matchMedia("(display-mode: standalone)").matches
        || (navigator as Navigator & {standalone?: boolean}).standalone;
      if (appleMobile && !standalone) {
        setMessage("On iPhone or iPad, open Share → Add to Home Screen, then open CargoMatch from its icon to enable alerts.");
        return;
      }
      if (!window.isSecureContext || !("serviceWorker" in navigator) || !("PushManager" in window) || !("Notification" in window)) {
        setMessage("This browser does not support CargoMatch alerts.");
        return;
      }
      const settings = await getPushSettings();
      if (!current) return;
      if (!settings.public_key) {
        setMessage("Browser alerts are unavailable on this installation.");
        return;
      }
      await navigator.serviceWorker.register("/push-worker.js");
      const worker = await navigator.serviceWorker.ready;
      const subscription = await worker.pushManager.getSubscription();
      const registered = subscription && settings.registered.includes(await fingerprint(subscription.endpoint));
      if (!current) return;
      registration.current = worker;
      setPublicKey(settings.public_key);
      setActive(Boolean(registered));
      setMessage(registered ? "Shipment alerts are enabled on this device." : "Get updates when a provider replies or your shipment moves.");
    }
    void prepare().catch(() => { if (current) setMessage("Browser alerts could not be set up. Reload to try again."); });
    return () => { current = false; };
  }, []);

  async function manage(action: "subscribe" | "unsubscribe" | "test") {
    const worker = registration.current;
    if (!worker || !publicKey) return;
    setBusy(true);
    try {
      if (action === "subscribe" && await Notification.requestPermission() !== "granted") {
        setMessage("Allow notifications in your browser or device settings, then try again.");
        return;
      }
      let subscription = await worker.pushManager.getSubscription();
      if (action === "subscribe") {
        const applicationServerKey = decodeKey(publicKey);
        const existingKey = new Uint8Array(subscription?.options.applicationServerKey ?? new ArrayBuffer(0));
        if (subscription && (existingKey.length !== applicationServerKey.length ||
          !existingKey.every((byte, index) => byte === applicationServerKey[index]))) {
          await subscription.unsubscribe();
          subscription = null;
        }
        subscription ??= await worker.pushManager.subscribe({userVisibleOnly: true, applicationServerKey});
      }
      if (!subscription) {
        setActive(false);
        setMessage("Enable notifications to get alerts on this device.");
        return;
      }
      await updatePushSubscription(action, subscription);
      if (action === "unsubscribe") await subscription.unsubscribe();
      setActive(action !== "unsubscribe");
      setMessage({subscribe: "Shipment alerts are enabled on this device.", unsubscribe: "Shipment alerts are off on this device.",
        test: "Test notification sent."}[action]);
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Browser alerts could not be updated.");
    } finally {
      setBusy(false);
    }
  }

  return <section className="cm-card grid gap-3" aria-labelledby="browser-notifications-heading">
    <h2 id="browser-notifications-heading" className="text-lg font-semibold">Browser notifications</h2>
    <p role="status">{message}</p>
    {publicKey && <div className="flex flex-wrap gap-2">
      <button type="button" className={btnGhost} disabled={busy}
        onClick={() => void manage(active ? "unsubscribe" : "subscribe")}>
        {active ? "Turn off notifications" : "Enable notifications"}
      </button>
      {active && <button type="button" className={btnGhost} disabled={busy} onClick={() => void manage("test")}>
        Send test notification
      </button>}
    </div>}
  </section>;
}
