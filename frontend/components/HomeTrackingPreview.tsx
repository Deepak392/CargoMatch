"use client";

import Link from "next/link";
import {useEffect, useState, type CSSProperties} from "react";

const duration = 2600;
const previewStates = {
  pickup: {status: "Ready at pickup", action: "Play preview", icon: "▶"},
  transit: {status: "In transit", action: "Stop preview", icon: "■"},
  delivered: {status: "Delivered", action: "Reset preview", icon: "↻"},
} as const;

export default function HomeTrackingPreview() {
  const [stage, setStage] = useState<keyof typeof previewStates>("pickup");
  const {status, action, icon} = previewStates[stage];

  useEffect(() => {
    if (stage !== "transit") return;
    const timer = window.setTimeout(() => setStage("delivered"), duration);
    return () => window.clearTimeout(timer);
  }, [stage]);

  function handlePreview() {
    if (stage !== "pickup") {
      setStage("pickup");
      return;
    }
    setStage(window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "delivered" : "transit");
  }

  return <section className="home-tracking-preview" aria-label="Sample shipment preview" data-stage={stage}
    style={{"--preview-duration": `${duration}ms`} as CSSProperties}>
    <div className="home-tracking-title">
      <span>Sample shipment</span>
      <span className="home-tracking-status" role="status">{status}</span>
    </div>
    <div className="home-tracking-line" aria-hidden="true">
      <span className="home-tracking-fill" />
      <span className="home-tracking-traveler"><span className="home-tracking-marker" /></span>
    </div>
    <div className="home-tracking-stops"><span>Guindy pickup</span><span>Adyar delivery</span></div>
    <div className="home-tracking-actions">
      <button type="button" className="home-tracking-play" onClick={handlePreview}>
        <span aria-hidden="true">{icon}</span>{action}
      </button>
      <Link className="home-tracking-link" href="/requests/tracking-demo">
        Try the tracking demo <span className="home-tracking-arrow" aria-hidden="true">↗</span>
      </Link>
    </div>
  </section>;
}
