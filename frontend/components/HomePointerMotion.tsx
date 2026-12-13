"use client";

import {useEffect, useRef, type ReactNode} from "react";

export default function HomePointerMotion({children}: {children: ReactNode}) {
  const rootRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const root = rootRef.current;
    if (!root) return;
    const motion = window.matchMedia("(hover: hover) and (pointer: fine) and (prefers-reduced-motion: no-preference)");
    let active: HTMLElement | null = null;
    let frame = 0;

    function clear() {
      cancelAnimationFrame(frame);
      active?.removeAttribute("data-pointer-active");
      active = null;
    }

    function move(event: PointerEvent) {
      const surface = event.target instanceof Element ? event.target.closest<HTMLElement>("[data-home-reactive]") : null;
      if (!motion.matches || event.pointerType !== "mouse" || !surface) {
        clear();
        return;
      }
      if (active !== surface) clear();
      active = surface;
      cancelAnimationFrame(frame);
      frame = requestAnimationFrame(() => {
        const {left, top, width, height} = surface.getBoundingClientRect();
        const x = Math.min(1, Math.max(0, (event.clientX - left) / width));
        const y = Math.min(1, Math.max(0, (event.clientY - top) / height));
        surface.style.setProperty("--pointer-x", `${x * 100}%`);
        surface.style.setProperty("--pointer-y", `${y * 100}%`);
        surface.style.setProperty("--scene-x", `${(x - 0.5) * -18}px`);
        surface.style.setProperty("--scene-y", `${(y - 0.5) * -10}px`);
        surface.setAttribute("data-pointer-active", "");
      });
    }

    root.addEventListener("pointermove", move, {passive: true});
    root.addEventListener("pointerleave", clear);
    motion.addEventListener("change", clear);
    return () => {
      root.removeEventListener("pointermove", move);
      root.removeEventListener("pointerleave", clear);
      motion.removeEventListener("change", clear);
      clear();
    };
  }, []);

  return <div className="home-layout" ref={rootRef}>{children}</div>;
}
