"use client";

import { useEffect, useRef } from "react";

import { finePointer, isPhone, motion, prefersCalm } from "@/lib/motion";
import { SHAPES, type Shape } from "@/lib/world";

const GLYPHS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789<>/_";

/** Text that scrambles and then resolves, letter by letter. */
function scramble(element: HTMLElement) {
  const text = element.dataset.text ?? element.textContent ?? "";
  element.dataset.text = text;
  let step = 0;
  const tick = () => {
    step++;
    element.textContent = [...text]
      .map((c, i) => (c === " " || i < step / 2 ? c : GLYPHS[Math.floor(Math.random() * GLYPHS.length)]))
      .join("");
    if (step / 2 < text.length) requestAnimationFrame(tick);
    else element.textContent = text;
  };
  tick();
}

/**
 * Everything that makes the page move as one world: smooth scrolling, the particle cloud,
 * reveals, the cursor ring, magnetic buttons and the scroll progress bar.
 */
export function Experience() {
  const canvas = useRef<HTMLCanvasElement>(null);
  const bar = useRef<HTMLDivElement>(null);
  const ring = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const calm = prefersCalm();
    const cleanups: (() => void)[] = [];
    const on = <K extends keyof DocumentEventMap>(type: K, handler: (event: DocumentEventMap[K]) => void) => {
      document.addEventListener(type, handler, { passive: true });
      cleanups.push(() => document.removeEventListener(type, handler));
    };

    // Reveal headings and panels once as they come into view.
    const reveal = new IntersectionObserver(
      (entries) => {
        for (const entry of entries) {
          if (!entry.isIntersecting) continue;
          entry.target.classList.add("in");
          reveal.unobserve(entry.target);
        }
      },
      { rootMargin: "0px 0px -12% 0px" },
    );
    document.querySelectorAll("[data-reveal]").forEach((element) => reveal.observe(element));
    cleanups.push(() => reveal.disconnect());

    // The section in the middle of the screen decides the cloud's shape.
    const sections = new IntersectionObserver(
      (entries) => {
        for (const entry of entries) {
          if (entry.isIntersecting) motion.section = (entry.target as HTMLElement).dataset.world!;
        }
      },
      { rootMargin: "-50% 0px -50% 0px" },
    );
    document.querySelectorAll("[data-world]").forEach((element) => sections.observe(element));
    cleanups.push(() => sections.disconnect());

    on("mouseover", (event) => {
      const target = (event.target as HTMLElement).closest<HTMLElement>("[data-scramble]");
      if (target && !calm && !target.contains(event.relatedTarget as Node)) scramble(target);
    });

    let lenis: { raf: (time: number) => void; destroy: () => void } | null = null;
    if (!calm) {
      import("lenis").then(({ default: Lenis }) => {
        const instance = new Lenis({ anchors: { offset: -64 }, lerp: 0.11 });
        instance.on("scroll", (state: { velocity: number }) => (motion.velocity = state.velocity));
        lenis = instance;
      });
    }
    cleanups.push(() => lenis?.destroy());

    const fine = finePointer() && !calm;
    const point = { x: -100, y: -100 };
    const shown = { x: -100, y: -100, grow: 0 };
    let hovering = false;
    on("pointermove", (event) => {
      point.x = event.clientX;
      point.y = event.clientY;
      motion.mouseX = (event.clientX / innerWidth) * 2 - 1;
      motion.mouseY = -((event.clientY / innerHeight) * 2 - 1);
      const target = (event.target as HTMLElement).closest?.("a,button,input,[role=button],label,summary");
      hovering = !!target;
      if (!fine) return;
      // Buttons lean toward the pointer.
      document.querySelectorAll<HTMLElement>(".magnet").forEach((button) => {
        const box = button.getBoundingClientRect();
        const dx = event.clientX - (box.left + box.width / 2);
        const dy = event.clientY - (box.top + box.height / 2);
        const near = Math.hypot(dx, dy) < Math.max(box.width, box.height) * 0.9;
        button.style.translate = near ? `${dx * 0.22}px ${dy * 0.3}px` : "";
      });
    });

    let world: import("@/lib/world").World | null = null;
    let visible = !document.hidden;
    const onVisibility = () => (visible = !document.hidden);
    document.addEventListener("visibilitychange", onVisibility);
    cleanups.push(() => document.removeEventListener("visibilitychange", onVisibility));
    // The cloud loads after the page has painted, so it never delays the first view.
    const idle = setTimeout(() => {
      import("@/lib/world").then(({ createWorld }) => {
        try {
          world = createWorld(canvas.current!, isPhone(), calm);
          canvas.current!.classList.add("on");
        } catch (error) {
          console.error(error);
        }
      });
    }, 300);
    cleanups.push(() => clearTimeout(idle));

    let before = performance.now();
    let request = 0;
    let lastSection = "";
    const tick = (now: number) => {
      request = requestAnimationFrame(tick);
      const dt = Math.min(0.1, (now - before) / 1000);
      before = now;
      lenis?.raf(now);
      if (!lenis) motion.velocity *= 0.9;
      const room = document.documentElement.scrollHeight - innerHeight;
      motion.progress = room > 0 ? scrollY / room : 0;
      bar.current!.style.transform = `scaleX(${motion.progress})`;
      // Lines that draw themselves as their section passes the middle of the screen.
      for (const line of document.querySelectorAll<HTMLElement>("[data-draw]")) {
        const box = line.getBoundingClientRect();
        if (box.bottom < 0 || box.top > innerHeight) continue;
        line.style.setProperty("--p", String(Math.max(0, Math.min(1, (innerHeight * 0.55 - box.top) / box.height))));
      }
      if (fine) {
        const k = 1 - Math.exp(-dt * 18);
        shown.x += (point.x - shown.x) * k;
        shown.y += (point.y - shown.y) * k;
        shown.grow += ((hovering ? 1 : 0) - shown.grow) * k;
        ring.current!.style.transform = `translate(${shown.x}px,${shown.y}px) translate(-50%,-50%) scale(${1 + shown.grow * 1.4})`;
      }
      // In calm mode the cloud is drawn only when its section changes.
      const section = (SHAPES.includes(motion.section as Shape) ? motion.section : "hero") as Shape;
      if (world && visible && (!calm || section !== lastSection)) {
        world.frame(dt, section, [motion.mouseX, motion.mouseY], motion.velocity);
        lastSection = section;
      }
    };
    request = requestAnimationFrame(tick);
    cleanups.push(() => cancelAnimationFrame(request));
    if (fine) document.documentElement.classList.add("ringed");

    return () => {
      cleanups.forEach((cleanup) => cleanup());
      world?.dispose();
      document.documentElement.classList.remove("ringed");
    };
  }, []);

  return (
    <>
      <canvas ref={canvas} className="world" aria-hidden="true" />
      <div ref={bar} className="progress" aria-hidden="true" />
      <div ref={ring} className="cursor" aria-hidden="true" />
    </>
  );
}
