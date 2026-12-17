"use client";

import { useEffect, useRef, useState } from "react";

import { prefersCalm } from "@/lib/motion";

const CATCHES = ["bad releases", "slow databases", "dropped connections", "leaking memory", "flaky providers"];

// An icosahedron, like the crystal that stands for Claude in the 3D town.
const T = (1 + Math.sqrt(5)) / 2;
const POINTS = [
  [-1, T, 0], [1, T, 0], [-1, -T, 0], [1, -T, 0], [0, -1, T], [0, 1, T],
  [0, -1, -T], [0, 1, -T], [T, 0, -1], [T, 0, 1], [-T, 0, -1], [-T, 0, 1],
].map(([x, y, z]) => [x / 1.9, y / 1.9, z / 1.9]);
const FACES = [
  [0, 11, 5], [0, 5, 1], [0, 1, 7], [0, 7, 10], [0, 10, 11], [1, 5, 9], [5, 11, 4], [11, 10, 2], [10, 7, 6], [7, 1, 8],
  [3, 9, 4], [3, 4, 2], [3, 2, 6], [3, 6, 8], [3, 8, 9], [4, 9, 5], [2, 4, 11], [6, 2, 10], [8, 6, 7], [9, 8, 1],
];

/** The crystal turns slowly; each face is shaded by how much it faces the light. */
function Crystal() {
  const svg = useRef<SVGSVGElement>(null);
  useEffect(() => {
    const polygons = [...svg.current!.querySelectorAll("polygon")];
    const calm = prefersCalm();
    let request = 0;
    let onScreen = true;
    const watch = new IntersectionObserver(([entry]) => (onScreen = entry.isIntersecting));
    watch.observe(svg.current!);
    const draw = (now: number) => {
      if (!calm) request = requestAnimationFrame(draw);
      if (!onScreen) return;
      const a = calm ? 0.6 : now / 4200;
      const b = 0.45 + (calm ? 0 : Math.sin(now / 3100) * 0.15);
      const turned = POINTS.map(([x, y, z]) => {
        const x1 = x * Math.cos(a) + z * Math.sin(a);
        const z1 = -x * Math.sin(a) + z * Math.cos(a);
        return [x1, y * Math.cos(b) - z1 * Math.sin(b), y * Math.sin(b) + z1 * Math.cos(b)];
      });
      const faces = FACES.map((face) => {
        const [p, q, r] = face.map((i) => turned[i]);
        const u = [q[0] - p[0], q[1] - p[1], q[2] - p[2]];
        const v = [r[0] - p[0], r[1] - p[1], r[2] - p[2]];
        const n = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]];
        const length = Math.hypot(...n);
        return { face, depth: p[2] + q[2] + r[2], facing: n[2] / length, light: (n[0] * -0.4 + n[1] * 0.6 + n[2] * 0.7) / length };
      });
      faces.sort((m, n) => m.depth - n.depth);
      faces.forEach(({ face, facing, light }, i) => {
        const polygon = polygons[i];
        polygon.setAttribute("points", face.map((k) => `${(turned[k][0] * 100).toFixed(1)},${(-turned[k][1] * 100).toFixed(1)}`).join(" "));
        const l = Math.max(0, light);
        polygon.setAttribute("fill", facing > 0 ? `hsl(${268 - l * 30} 95% ${30 + l * 42}%)` : "hsl(270 80% 18%)");
      });
    };
    request = requestAnimationFrame(draw);
    return () => {
      cancelAnimationFrame(request);
      watch.disconnect();
    };
  }, []);
  return (
    <svg ref={svg} viewBox="-110 -110 220 220" className="crystal" aria-hidden="true">
      {FACES.map((_, i) => (
        <polygon key={i} stroke="rgba(255,220,150,.55)" strokeWidth="0.8" strokeLinejoin="round" />
      ))}
    </svg>
  );
}

/** A big opening: three layers of type and the crystal, each moving at its own speed. */
export function Hero() {
  const hero = useRef<HTMLElement>(null);
  const [word, setWord] = useState(0);

  useEffect(() => {
    if (prefersCalm()) return;
    const cycle = setInterval(() => setWord((n) => (n + 1) % CATCHES.length), 2300);
    const layers = [...hero.current!.querySelectorAll<HTMLElement>("[data-speed]")];
    let request = 0;
    const move = () => {
      request = requestAnimationFrame(move);
      const y = scrollY;
      if (y > innerHeight * 1.2) return;
      for (const layer of layers) layer.style.translate = `0 ${(y * Number(layer.dataset.speed)).toFixed(1)}px`;
    };
    request = requestAnimationFrame(move);
    return () => {
      clearInterval(cycle);
      cancelAnimationFrame(request);
    };
  }, []);

  return (
    <section className="hero" id="top" data-world="hero" ref={hero}>
      <p className="kicker mono" data-speed="-0.1">
        An AI investigator, put to the test
      </p>
      <h1 className="display">
        <span className="line one" data-speed="0.32">
          We break it.
        </span>
        <span className="gem" data-speed="0.12">
          <Crystal />
        </span>
        <span className="line two" data-speed="-0.06">
          Claude finds <em>why.</em>
        </span>
      </h1>
      <p className="catch" data-speed="-0.12">
        <span>Built to catch</span>{" "}
        <span className="words" aria-hidden="true">
          {CATCHES.map((text, i) => (
            <span key={text} className={i === word ? "now" : i === (word + CATCHES.length - 1) % CATCHES.length ? "gone" : ""}>
              {text}
            </span>
          ))}
        </span>
        <span className="sr">{CATCHES.join(", ")}</span>
      </p>
      <a className="down mono" href="#story" data-speed="-0.12">
        Scroll to see how
      </a>
    </section>
  );
}
