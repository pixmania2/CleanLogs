"use client";

import { useEffect, useRef } from "react";

import { motion, prefersCalm } from "@/lib/motion";

const PARTS = ["Java 25", "Spring Boot", "Python 3.13", "FastAPI", "Kafka", "Postgres", "ClickHouse", "OpenTelemetry", "Toxiproxy", "k6", "Claude", "MCP", "Next.js", "three.js"];

/** What the platform is made of, in a row that runs faster as you scroll, and backwards when you scroll up. */
export function Ticker() {
  const track = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (prefersCalm()) return;
    const element = track.current!;
    let offset = 0;
    let direction = 1;
    let onScreen = false;
    let before = performance.now();
    let request = 0;
    const watch = new IntersectionObserver(([entry]) => (onScreen = entry.isIntersecting));
    watch.observe(element);
    const move = (now: number) => {
      request = requestAnimationFrame(move);
      const dt = Math.min(0.1, (now - before) / 1000);
      before = now;
      if (!onScreen) return;
      if (Math.abs(motion.velocity) > 0.5) direction = Math.sign(motion.velocity);
      offset += dt * direction * (40 + Math.min(900, Math.abs(motion.velocity) * 40));
      const half = element.scrollWidth / 2;
      offset = ((offset % half) + half) % half;
      element.style.transform = `translateX(${-offset}px)`;
    };
    request = requestAnimationFrame(move);
    return () => {
      cancelAnimationFrame(request);
      watch.disconnect();
    };
  }, []);

  return (
    <div className="ticker" aria-label={`Built with ${PARTS.join(", ")}`} role="img">
      <div ref={track}>
        {[0, 1].map((copy) =>
          PARTS.map((part) => (
            <span key={`${copy}-${part}`} aria-hidden="true">
              {part}
            </span>
          )),
        )}
      </div>
    </div>
  );
}
