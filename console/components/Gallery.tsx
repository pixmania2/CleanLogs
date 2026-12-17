"use client";

import { useEffect, useRef } from "react";

import { Split } from "@/components/Split";
import { DECK, FAMILY_NAMES, FAULTS, type Incident, familyOf, shortHarm } from "@/lib/incidents";
import { prefersCalm } from "@/lib/motion";

/**
 * The 12 faults side by side. On a wide screen the row slides sideways while you scroll down;
 * on a phone, or with reduced motion, it is a row you swipe.
 */
export function Gallery({ onPick }: { onPick: (incident: Incident) => void }) {
  const section = useRef<HTMLElement>(null);
  const track = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const outer = section.current!;
    const row = track.current!;
    const wide = matchMedia("(min-width:901px)");
    let request = 0;
    const fit = () => {
      const pinned = wide.matches && !prefersCalm();
      outer.classList.toggle("pinned", pinned);
      outer.style.height = pinned ? `${row.scrollWidth - innerWidth + innerHeight}px` : "";
      if (!pinned) row.style.transform = "";
    };
    const move = () => {
      request = requestAnimationFrame(move);
      if (!outer.classList.contains("pinned")) return;
      const box = outer.getBoundingClientRect();
      const room = row.scrollWidth - innerWidth;
      const k = Math.max(0, Math.min(1, -box.top / Math.max(1, box.height - innerHeight)));
      if (box.bottom > 0 && box.top < innerHeight) row.style.transform = `translateX(${-k * room}px)`;
    };
    fit();
    request = requestAnimationFrame(move);
    const watch = new ResizeObserver(fit);
    watch.observe(row);
    wide.addEventListener("change", fit);
    return () => {
      cancelAnimationFrame(request);
      watch.disconnect();
      wide.removeEventListener("change", fit);
    };
  }, []);

  return (
    <section className="gallery" id="faults" data-world="faults" ref={section} aria-labelledby="faults-title">
      <div className="gallery-frame">
        <div className="gallery-head">
          <span className="kicker mono">The fault lab</span>
          <Split id="faults-title" text="Twelve ways to break it" />
        </div>
        <div className="gallery-row" ref={track}>
          {DECK.map((incident, i) => (
            <button
              type="button"
              key={incident.name}
              className={`shot glass ${familyOf(incident)}`}
              onClick={() => {
                onPick(incident);
                document.getElementById("replay")?.scrollIntoView();
              }}
            >
              <span className="shot-n mono">{String(i + 1).padStart(2, "0")}</span>
              <small className="mono">{FAMILY_NAMES[familyOf(incident)]}</small>
              <b>{FAULTS[incident.name]}</b>
              <span className="shot-harm">{shortHarm(incident)}</span>
              <span className="shot-go mono">Replay it →</span>
            </button>
          ))}
        </div>
      </div>
    </section>
  );
}
