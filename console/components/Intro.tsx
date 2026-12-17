"use client";

import { useEffect, useRef } from "react";

const LENGTH = 3200;

/**
 * A short star-warp into the page, once a session. A script in the layout decides before the
 * first paint whether to show it, so the page never flashes underneath.
 */
export function Intro() {
  const box = useRef<HTMLDivElement>(null);
  const canvas = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const root = document.documentElement;
    if (!root.hasAttribute("data-intro")) return;
    sessionStorage.setItem("cleanlogs-intro", "seen");
    const element = box.current!;
    const context = canvas.current!.getContext("2d")!;
    const ratio = Math.min(1.5, devicePixelRatio);
    const stars = Array.from({ length: innerWidth < 700 ? 260 : 520 }, () => ({
      x: (Math.random() - 0.5) * 2,
      y: (Math.random() - 0.5) * 2,
      z: Math.random(),
      gold: Math.random() < 0.18,
    }));
    let done = false;
    let request = 0;
    const start = performance.now();
    const finish = () => {
      if (done) return;
      done = true;
      element.classList.add("out");
      setTimeout(() => {
        root.removeAttribute("data-intro");
        cancelAnimationFrame(request);
      }, 700);
    };
    const draw = (now: number) => {
      request = requestAnimationFrame(draw);
      const t = (now - start) / LENGTH;
      if (t >= 1) finish();
      const w = (canvas.current!.width = innerWidth * ratio);
      const h = (canvas.current!.height = innerHeight * ratio);
      const speed = 0.004 + Math.pow(Math.min(1, t), 3) * 0.08;
      context.fillStyle = "#05030c";
      context.fillRect(0, 0, w, h);
      context.lineCap = "round";
      for (const star of stars) {
        const from = star.z;
        star.z -= speed;
        if (star.z <= 0.02) {
          star.z = 1;
          continue;
        }
        const project = (z: number) => [w / 2 + (star.x / z) * w * 0.25, h / 2 + (star.y / z) * w * 0.25];
        const [x1, y1] = project(from);
        const [x2, y2] = project(star.z);
        context.strokeStyle = star.gold ? "rgba(255,200,90,.9)" : "rgba(190,150,255,.85)";
        context.lineWidth = (1 - star.z) * 2.6 * ratio;
        context.beginPath();
        context.moveTo(x1, y1);
        context.lineTo(x2, y2);
        context.stroke();
      }
    };
    request = requestAnimationFrame(draw);
    const skip = () => finish();
    addEventListener("keydown", skip);
    element.addEventListener("pointerdown", skip);
    return () => {
      cancelAnimationFrame(request);
      removeEventListener("keydown", skip);
      element.removeEventListener("pointerdown", skip);
    };
  }, []);

  return (
    <div ref={box} className="intro" role="presentation">
      <canvas ref={canvas} aria-hidden="true" />
      <p className="intro-word">
        Clean<i>Logs</i>
      </p>
      <button type="button" className="intro-skip mono">
        Skip intro
      </button>
    </div>
  );
}
