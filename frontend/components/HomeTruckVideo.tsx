"use client";

import {useEffect, useRef} from "react";

export default function HomeTruckVideo() {
  const videoRef = useRef<HTMLVideoElement>(null);

  useEffect(() => {
    const video = videoRef.current;
    if (!video) return;
    const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
    const saveData = (navigator as Navigator & {connection?: {saveData?: boolean}}).connection?.saveData;
    let visible = false;

    function updatePlayback() {
      if (!video) return;
      if (!visible || document.hidden || reducedMotion.matches || saveData) {
        video.pause();
      } else if (video.paused) {
        void video.play().catch(() => {});
      }
    }

    const observer = new IntersectionObserver(([entry]) => {
      visible = entry.isIntersecting;
      updatePlayback();
    });
    observer.observe(video);
    reducedMotion.addEventListener("change", updatePlayback);
    document.addEventListener("visibilitychange", updatePlayback);
    return () => {
      observer.disconnect();
      reducedMotion.removeEventListener("change", updatePlayback);
      document.removeEventListener("visibilitychange", updatePlayback);
    };
  }, []);

  // Pexels footage by Amar Preciado (9856371), Amanat Ali Warraich (20593707) and Tima Miroshnichenko (6169116).
  return <video id="home-truck-video" className="home-truck-video" ref={videoRef} aria-hidden="true"
    poster="/cargo-intercity-poster.webp" src="/cargo-intercity-motion.mp4" muted loop playsInline preload="none" />;
}
