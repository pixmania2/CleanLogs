import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";

import type { Incident } from "@/lib/incidents";

type Spot = [x: number, z: number];

/** Where each part of the platform stands in the model town. */
export const PLACES: Record<string, { at: Spot; tag: string; high: number }> = {
  customer: { at: [-10, 0], tag: "Customers", high: 2 },
  "order-service": { at: [-5, 0], tag: "Order", high: 3.1 },
  "restaurant-service": { at: [-1, -5.2], tag: "Restaurant", high: 2.7 },
  "payment-service": { at: [1.6, -0.4], tag: "Payment", high: 3 },
  "payment-provider": { at: [8.2, -0.4], tag: "Payment provider", high: 4.4 },
  postgres: { at: [-1, 3.2], tag: "Postgres", high: 2.6 },
  kafka: { at: [-5, 7], tag: "Kafka queue", high: 1.6 },
  "delivery-service": { at: [7, 8.4], tag: "Delivery", high: 2.5 },
  "notification-service": { at: [7, 4.6], tag: "Notification", high: 3.6 },
};

// Faults on a connection are shown between two services.
const BETWEEN: Record<string, [string, string]> = {
  "slow-database-network": ["payment-service", "postgres"],
  "slow-payment-provider": ["payment-service", "payment-provider"],
  "payment-provider-down": ["payment-service", "payment-provider"],
  "dropped-connections": ["order-service", "restaurant-service"],
};

/** What the page wants the model to show. The page changes it, the model reads it every frame. */
export type View = {
  incident: Incident | null;
  t: number; // Seconds from when the incident was opened.
  showFault: boolean;
  replay: boolean;
  step: number;
  alerts: Set<string>;
  reading: string | null;
  named: string | null;
};

export type Scene = { frame: (dt: number) => void; dispose: () => void };

const SHOTS = [
  [[-13, 16, 24], [-0.6, 0, 1.6]],
  [[-9, 15, 22], [-0.5, 0, 2]],
  [[7, 14, 19], [1, 0, 1]],
  [[-2, 19, 19], [0, 0, 1.5]],
  [[12, 15, 20], [0, 1.8, 1.2]],
  [[0, 17, 21], [0, 0, 1.4]],
].map((shot) => shot.map((p) => new THREE.Vector3(...p)));

const SPARK = { save: "#b26bff", event: "#ffc23d", ping: "#ff4fd8" };

export function createScene(
  stage: HTMLElement,
  canvas: HTMLCanvasElement,
  tags: HTMLElement,
  view: View,
  calm: boolean,
): Scene {
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true });
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFShadowMap;
  const world = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(32, 1, 0.1, 200);
  const look = new THREE.Vector3(0, 0, 1);
  const sky = new THREE.HemisphereLight(0xffffff, 0x8899aa, 1.6);
  const sun = new THREE.DirectionalLight(0xfff1dc, 2.6);
  sun.position.set(-9, 18, 9);
  sun.castShadow = true;
  sun.shadow.mapSize.set(1024, 1024);
  Object.assign(sun.shadow.camera, { left: -16, right: 16, top: 16, bottom: -16 });
  world.add(sky, sun);

  const paint = (color: string, more: THREE.MeshStandardMaterialParameters = {}) =>
    new THREE.MeshStandardMaterial({ color, roughness: 0.75, ...more });
  const wall = paint("#fff8ec");
  const dark = paint("#2a1b4d");
  const glass = paint("#5ee7ff", { roughness: 0.2, emissive: "#1ab8e0", emissiveIntensity: 0.25 });
  const pinkRoof = paint("#ff4f8b");
  const purple = paint("#8b3dff");
  const gold = paint("#ffc23d", { emissive: "#ff9d00", emissiveIntensity: 0.12 });
  const violet = paint("#6c2bd9");
  const pink = paint("#ff4fd8", { emissive: "#ff2fc8", emissiveIntensity: 0.3 });
  const lilac = paint("#b9a8e6");
  const paper = paint("#e0a96a");
  const failed = paint("#ff2a4d", { emissive: "#ff0030", emissiveIntensity: 0.8 });
  const tarmac = paint("#cdbdf0");
  const grass = paint("#e7dcff");
  const leaves = [paint("#7b4dff"), paint("#ffb92e")];
  const neon = new THREE.LineBasicMaterial({ color: "#8b3dff", transparent: true, opacity: 0.55 });

  const solid = (geometry: THREE.BufferGeometry, material: THREE.Material, x = 0, y = 0, z = 0) => {
    const mesh = new THREE.Mesh(geometry, material);
    mesh.position.set(x, y, z);
    mesh.castShadow = mesh.receiveShadow = true;
    return mesh;
  };
  const box = (w: number, h: number, d: number, m: THREE.Material, x = 0, y = 0, z = 0) =>
    solid(new THREE.BoxGeometry(w, h, d), m, x, y + h / 2, z);
  const post = (r: number, h: number, m: THREE.Material, x = 0, y = 0, z = 0, top = r) =>
    solid(new THREE.CylinderGeometry(top, r, h, 28), m, x, y + h / 2, z);
  const roof = (w: number, h: number, d: number, m: THREE.Material, x: number, y: number, z: number) => {
    const mesh = solid(new THREE.ConeGeometry(w * 0.72, h, 4).rotateY(Math.PI / 4), m, x, y + h / 2, z);
    mesh.scale.z = d / w;
    return mesh;
  };
  const at = (name: string) => PLACES[name].at;

  world.add(box(27, 0.6, 21, grass, -0.5, -0.6, 1.4));
  const grid = new THREE.GridHelper(27, 27, "#b48cff", "#b48cff");
  grid.scale.z = 21 / 27;
  grid.position.set(-0.5, 0.01, 1.4);
  const gridLines = grid.material as THREE.LineBasicMaterial;
  gridLines.transparent = true;
  world.add(grid);

  const kafkaEnd: Spot = [3, 7];
  const road = (a: Spot, b: Spot) => {
    const mesh = box(Math.hypot(b[0] - a[0], b[1] - a[1]), 0.04, 0.9, tarmac, (a[0] + b[0]) / 2, 0, (a[1] + b[1]) / 2);
    mesh.rotation.y = -Math.atan2(b[1] - a[1], b[0] - a[0]);
    mesh.castShadow = false;
    world.add(mesh);
  };
  for (const [a, b] of [
    ["customer", "order-service"],
    ["order-service", "restaurant-service"],
    ["order-service", "payment-service"],
    ["payment-service", "payment-provider"],
    ["order-service", "kafka"],
  ]) road(at(a), at(b));
  // Only bags use roads. Services that only exchange messages get a cable instead.
  road(kafkaEnd, at("delivery-service"));

  const buildings: Record<string, THREE.Group> = {};
  const build = (name: string, ...parts: THREE.Mesh[]) => {
    const group = new THREE.Group();
    group.add(...parts);
    for (const part of parts) part.add(new THREE.LineSegments(new THREE.EdgesGeometry(part.geometry, 35), neon));
    group.position.set(at(name)[0], 0, at(name)[1]);
    world.add(group);
    buildings[name] = group;
  };
  build(
    "customer",
    ...[pinkRoof, violet, gold].flatMap((m, i) => {
      const x = i % 2 ? 0.35 : -0.3;
      const z = (i - 1) * 1.5;
      return [box(0.9, 0.8, 0.8, wall, x, 0, z), roof(1, 0.5, 1, m, x, 0.8, z)];
    }),
  );
  // A giant phone, because orders start in an app.
  build(
    "order-service",
    box(1.9, 2.5, 0.4, dark),
    box(1.6, 2.1, 0.06, glass, 0, 0.2, 0.22),
    box(1.2, 0.3, 0.08, gold, 0, 1.75, 0.25),
    box(1.2, 0.3, 0.08, wall, 0, 1.25, 0.25),
    box(1.2, 0.36, 0.08, purple, 0, 0.5, 0.25),
  );
  const awning = [0, 1, 2, 3, 4].map((i) => {
    const strip = box(0.5, 0.1, 0.8, i % 2 ? wall : pinkRoof, -1 + i * 0.5, 1.15, 1.15);
    strip.rotation.x = 0.35;
    return strip;
  });
  build(
    "restaurant-service",
    box(2.5, 1.5, 1.7, wall),
    ...awning,
    box(1.5, 0.6, 0.06, glass, 0, 0.4, 0.87),
    post(0.16, 0.8, dark, 0.8, 1.5, -0.3),
    box(1.2, 0.35, 0.2, pinkRoof, 0, 1.5, 0.6),
  );
  build(
    "payment-service",
    box(2.4, 0.2, 2, lilac),
    ...[-0.85, -0.28, 0.28, 0.85].map((x) => post(0.13, 1.4, wall, x, 0.2, 0.7)),
    box(2, 1.4, 1, wall, 0, 0.2, -0.3),
    box(2.4, 0.2, 2, lilac, 0, 1.6),
    roof(2.3, 0.8, 1.9, purple, 0, 1.8, 0),
  );
  build(
    "payment-provider",
    box(1.7, 3.7, 1.7, violet),
    ...[0, 1, 2, 3].map((i) => box(1.2, 0.45, 0.06, glass, 0, 0.5 + i * 0.8, 0.87)),
    box(1, 0.3, 1, dark, 0, 3.7),
  );
  build(
    "postgres",
    ...[0, 1, 2].map((i) => post(1, 0.55, purple, 0, i * 0.65)),
    ...[0, 1].map((i) => post(0.92, 0.1, wall, 0, 0.55 + i * 0.65)),
  );
  build("kafka", box(8.6, 0.45, 1.3, dark, 4), ...[0, 1, 2, 3, 4, 5, 6, 7, 8].map((i) => box(0.12, 0.06, 1.1, lilac, i, 0.45)));
  build("delivery-service", box(2.4, 1.4, 1.8, wall), box(1.1, 1, 0.06, dark, -0.4, 0, 0.9), box(2.6, 0.2, 2, gold, 0, 1.4));
  build(
    "notification-service",
    box(1.5, 1.1, 1.4, wall),
    box(1.6, 0.15, 1.5, pink, 0, 1.1),
    post(0.06, 1.5, dark, 0, 1.2),
    solid(new THREE.SphereGeometry(0.2, 16, 12), pink, 0, 2.8, 0),
  );
  for (let i = 0; i < 40; i++) {
    const x = Math.cos(i * 2.4) * (8 + (i % 5));
    const z = 1.4 + Math.sin(i * 2.4) * (6.5 + (i % 4));
    const busy =
      Object.values(PLACES).some((p) => Math.hypot(p.at[0] - x, p.at[1] - z) < 2.5) ||
      (z > 5.5 && z < 8.5 && x < 8) ||
      z > 9.6;
    if (busy || Math.abs(x) > 12 || z < -8 || Math.abs(z) < 1) continue;
    world.add(post(0.09, 0.5, paper, x, 0, z), post(0.45, 1, leaves[i % 2], x, 0.4, z, 0));
  }

  const ring = (color: string) => {
    const mesh = new THREE.Mesh(
      new THREE.TorusGeometry(1.6, 0.09, 12, 60).rotateX(Math.PI / 2),
      new THREE.MeshBasicMaterial({ color }),
    );
    world.add(mesh);
    return mesh;
  };
  const faultRing = ring("#ff2a4d");
  const namedRing = ring("#ffc23d");
  const shape = new THREE.Shape(
    [[0.1, 1], [-0.5, -0.15], [-0.05, -0.15], [-0.2, -1], [0.5, 0.2], [0.05, 0.2]].map(([x, y]) => new THREE.Vector2(x, y)),
  );
  const bolt = solid(new THREE.ExtrudeGeometry(shape, { depth: 0.22, bevelEnabled: false }), failed);
  const mind = solid(
    new THREE.IcosahedronGeometry(0.75, 1),
    paint("#8b3dff", { emissive: "#b26bff", emissiveIntensity: 0.9, flatShading: true }),
    -1,
    7,
    1,
  );
  const beam = new THREE.Mesh(
    new THREE.CylinderGeometry(0.9, 0.08, 1, 24, 1, true),
    new THREE.MeshBasicMaterial({
      color: "#c58bff",
      transparent: true,
      opacity: 0.4,
      blending: THREE.AdditiveBlending,
      side: THREE.DoubleSide,
      depthWrite: false,
    }),
  );
  world.add(bolt, mind, beam);

  // Sparks show what the bags do not: saves to Postgres and events read from the queue.
  type Spark = { dot: THREE.Mesh; from: Spot; to: string; part: number; then?: () => void; done?: boolean };
  const sparkShape = new THREE.SphereGeometry(0.22, 14, 10);
  const haloShape = new THREE.SphereGeometry(0.55, 14, 10);
  const sparkLooks = Object.fromEntries(
    Object.entries(SPARK).map(([kind, color]) => [
      kind,
      [
        new THREE.MeshBasicMaterial({ color }),
        new THREE.MeshBasicMaterial({ color, transparent: true, opacity: 0.3, blending: THREE.AdditiveBlending, depthWrite: false }),
      ],
    ]),
  ) as unknown as Record<keyof typeof SPARK, [THREE.Material, THREE.Material]>;
  const sparks: Spark[] = [];
  const pulse: Record<string, number> = {};
  // The path a spark takes: straight across the ground, arcing up like a cable between two masts.
  const arc = (from: Spot, to: string, part: number) => {
    const b = at(to);
    return new THREE.Vector3(
      from[0] + (b[0] - from[0]) * part,
      1 + PLACES[to].high * 0.6 * part + Math.sin(part * Math.PI) * 3,
      from[1] + (b[1] - from[1]) * part,
    );
  };
  // Cables: one for every pair of services that send each other messages. A spark lights its cable up.
  type Cable = { material: THREE.MeshBasicMaterial; glow: number };
  const cables: Record<string, Cable> = {};
  const cableKey = (from: Spot, to: string) => `${from.join(",")}>${to}`;
  for (const [from, to, kind] of [
    [at("order-service"), "postgres", "save"],
    [at("payment-service"), "postgres", "save"],
    [kafkaEnd, "notification-service", "event"],
    [kafkaEnd, "restaurant-service", "event"],
    [at("notification-service"), "customer", "ping"],
  ] as [Spot, string, keyof typeof SPARK][]) {
    const path = new THREE.CatmullRomCurve3(Array.from({ length: 25 }, (_, i) => arc(from, to, i / 24)));
    const material = new THREE.MeshBasicMaterial({
      color: SPARK[kind],
      transparent: true,
      opacity: 0.25,
      blending: THREE.AdditiveBlending,
      depthWrite: false,
    });
    world.add(new THREE.Mesh(new THREE.TubeGeometry(path, 48, 0.05, 6), material));
    for (const end of [from, at(to)]) world.add(post(0.07, 1, dark, end[0], 0, end[1]));
    cables[cableKey(from, to)] = { material, glow: 0 };
  }
  const spark = (from: string | Spot, to: string, kind: keyof typeof SPARK, then?: () => void) => {
    const [core, halo] = sparkLooks[kind];
    const dot = new THREE.Mesh(sparkShape, core);
    dot.add(new THREE.Mesh(haloShape, halo));
    world.add(dot);
    sparks.push({ dot, from: typeof from === "string" ? at(from) : from, to, part: 0, then });
  };
  const moveSparks = (dt: number) => {
    for (const s of sparks) {
      s.part = Math.min(1, s.part + dt * 1.3);
      s.dot.position.copy(arc(s.from, s.to, s.part));
      const cable = cables[cableKey(s.from, s.to)];
      if (cable) cable.glow = 1;
      if (s.part === 1) {
        s.done = true;
        pulse[s.to] = 1;
        s.then?.();
      }
    }
    for (let i = sparks.length; i--; ) {
      if (sparks[i].done) {
        world.remove(sparks[i].dot);
        sparks.splice(i, 1);
      }
    }
    for (const name in pulse) pulse[name] = Math.max(0, pulse[name] - dt * 2.5);
    for (const cable of Object.values(cables)) {
      cable.glow = Math.max(0, cable.glow - dt * 1.6);
      cable.material.opacity = 0.25 + cable.glow * 0.75;
    }
  };

  // Orders: a paper bag that travels between the services, and goes home on a scooter.
  const ROUTE: Spot[] = [
    ...["customer", "order-service", "restaurant-service", "order-service", "payment-service", "payment-provider", "payment-service", "order-service", "kafka"].map(at),
    kafkaEnd,
    at("delivery-service"),
    [7, 10.6],
    [-11.6, 10.6],
    [-11.6, 2],
    at("customer"),
  ];
  const ORDERED = 1;
  const PRICED = 3;
  const PAID = 6;
  const ON_BELT = 8;
  const BELT_END = 9;
  const RIDING = 10;
  type Order = {
    group: THREE.Group;
    load: THREE.Group;
    scooter: THREE.Group;
    bag: THREE.Mesh;
    leg: number;
    part: number;
    wait: number;
    age: number;
    route: Spot[];
    side: number;
    stuck?: boolean;
    done?: boolean;
  };
  const bagShape = new THREE.BoxGeometry(0.42, 0.52, 0.32);
  const handleShape = new THREE.TorusGeometry(0.12, 0.025, 8, 16, Math.PI);
  const wheelShape = new THREE.CylinderGeometry(0.17, 0.17, 0.1, 16).rotateX(Math.PI / 2);
  const orders: Order[] = [];
  const newOrder = () => {
    const group = new THREE.Group();
    const load = new THREE.Group();
    const scooter = new THREE.Group();
    const bag = solid(bagShape, paper, 0, 0.26, 0);
    load.add(bag, solid(handleShape, dark, 0, 0.52, 0));
    scooter.add(
      solid(wheelShape, dark, -0.4, 0.17, 0),
      solid(wheelShape, dark, 0.4, 0.17, 0),
      box(0.95, 0.18, 0.24, pink, 0, 0.2),
      box(0.1, 0.5, 0.1, dark, 0.42, 0.3),
    );
    for (const part of [...load.children, ...scooter.children]) part.castShadow = part === bag;
    group.add(load, scooter);
    world.add(group);
    orders.push({ group, load, scooter, bag, leg: 0, part: 0, wait: 0, age: 0, route: ROUTE, side: (Math.random() - 0.5) * 0.5 });
  };
  // The share that fails and the slowness follow the recording, in steps of five seconds.
  const recorded = () => {
    const { incident, t } = view;
    if (!incident || t < incident.injected) return { broken: false, failing: 0, ms: 100 };
    const { seconds, values, measure, operation } = incident.chart;
    let step = 0;
    while (step + 1 < seconds.length && seconds[step + 1] <= t) step++;
    const atOrder = operation === "POST /orders";
    return {
      broken: true,
      failing: atOrder && measure === "failed" ? values[step] : 0,
      ms: atOrder && measure === "slowest" ? values[step] : 100,
    };
  };
  const target = new THREE.Vector3();
  let sinceOrder = 0;
  const moveOrders = (dt: number) => {
    sinceOrder += dt;
    if (sinceOrder > 0.62 && orders.length < 46) {
      sinceOrder = 0;
      newOrder();
    }
    const now = recorded();
    let piled = 0;
    let queued = 0;
    for (const order of orders) {
      if (order.stuck) {
        const k = piled++;
        order.group.position.lerp(target.set(3 - (k % 9) * 0.5, 0.5 + Math.floor(k / 9) * 0.55, k % 2 ? 7.28 : 6.72), 0.12);
        order.age += dt;
        order.done = order.age > (now.broken ? 16 : 1);
        continue;
      }
      if (order.wait > 0) {
        const k = queued++;
        order.wait -= dt;
        order.group.position.lerp(target.set(-6.2 - (k % 7) * 0.5, 0.05, 0.9 + Math.floor(k / 7) * 0.5), 0.15);
        continue;
      }
      const a = order.route[order.leg];
      const b = order.route[order.leg + 1];
      const length = Math.hypot(b[0] - a[0], b[1] - a[1]);
      const riding = order.leg >= RIDING;
      const onBelt = order.leg === ON_BELT && order.route === ROUTE;
      order.part = Math.min(1, order.part + (dt * (riding ? 5.2 : 4.2)) / length);
      const hop = calm || riding || onBelt ? 0 : Math.abs(Math.sin(order.part * length * 2.4)) * 0.22;
      order.group.position.set(
        a[0] + (b[0] - a[0]) * order.part,
        (onBelt ? 0.5 : 0.05) + hop,
        a[1] + (b[1] - a[1]) * order.part + order.side,
      );
      order.group.rotation.y = -Math.atan2(b[1] - a[1], b[0] - a[0]);
      order.scooter.visible = riding;
      order.load.position.y = riding ? 0.38 : 0;
      if (order.part < 1) continue;
      order.leg++;
      order.part = 0;
      const onRoute = order.route === ROUTE;
      if (onRoute && order.leg === ORDERED) {
        if (Math.random() < now.failing) {
          order.bag.material = failed;
          order.route = [ROUTE[1], ROUTE[0]];
          order.leg = 0;
        } else if (now.ms > 400) order.wait = Math.min(9, Math.log10(now.ms / 100) * 3);
      }
      if (onRoute && order.leg === PRICED && Math.random() < 0.6) spark("order-service", "postgres", "save");
      if (onRoute && order.leg === PAID && Math.random() < 0.6) spark("payment-service", "postgres", "save");
      if (onRoute && order.leg === BELT_END && now.broken && view.incident!.harm.failed < 0.3) {
        order.stuck = Math.random() < view.incident!.harm.undelivered;
      }
      if (onRoute && order.leg === BELT_END && !order.stuck && Math.random() < 0.7) {
        spark(kafkaEnd, "notification-service", "event", () => spark("notification-service", "customer", "ping"));
        if (Math.random() < 0.4) spark(kafkaEnd, "restaurant-service", "event");
      }
      order.done = order.leg >= order.route.length - 1;
    }
    for (let i = orders.length; i--; ) {
      if (orders[i].done) {
        world.remove(orders[i].group);
        orders.splice(i, 1);
      }
    }
  };
  for (let i = 0; i < 620; i++) {
    moveOrders(0.05);
    moveSparks(0.05);
  }

  const orbit = matchMedia("(pointer:fine)").matches ? new OrbitControls(camera, canvas) : null;
  if (orbit) {
    Object.assign(orbit, { enableZoom: false, enablePan: false, maxPolarAngle: 1.35, autoRotate: !calm, autoRotateSpeed: 0.35 });
    orbit.enabled = false;
  }
  camera.position.copy(SHOTS[0][0]);

  const label = (text: string, name: string) => {
    const element = document.createElement("span");
    element.textContent = text;
    element.className = name;
    tags.append(element);
    return element;
  };
  const labels = Object.fromEntries(Object.entries(PLACES).map(([name, place]) => [name, label(place.tag, "")]));
  const mindLabel = label("Claude", "ask");

  const theme = () => {
    const color = getComputedStyle(stage).backgroundColor;
    const night = Number(color.match(/[\d.]+/g)?.[0] ?? 255) < 90;
    world.background = new THREE.Color(color);
    world.fog = new THREE.Fog(world.background, 60, 120);
    sky.intensity = night ? 1.5 : 1.7;
    sun.intensity = night ? 2.2 : 2.7;
    grass.color.set(night ? "#1d1240" : "#ede4ff");
    tarmac.color.set(night ? "#3a2770" : "#cdbdf0");
    neon.color.set(night ? "#c58bff" : "#8b3dff");
    neon.opacity = night ? 0.85 : 0.45;
    gridLines.color.set(night ? "#7b3dff" : "#c3a6ff");
    gridLines.opacity = night ? 0.5 : 0.45;
    glass.emissiveIntensity = night ? 0.9 : 0.25;
  };
  theme();
  const themeWatch = new MutationObserver(theme);
  themeWatch.observe(document.documentElement, { attributes: true });
  const darkMode = matchMedia("(prefers-color-scheme:dark)");
  darkMode.addEventListener("change", theme);

  let width = 0;
  let height = 0;
  let clock = 0;
  let started = false;
  const fit = () => {
    const w = stage.clientWidth;
    const h = stage.clientHeight;
    if (!w || !h || (w === width && h === height)) return;
    width = w;
    height = h;
    renderer.setPixelRatio(Math.min(1.5, devicePixelRatio));
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
  };
  const up = new THREE.Vector3(0, 1, 0);
  const v = new THREE.Vector3();
  const pin = (element: HTMLElement) => {
    v.project(camera);
    element.style.transform = `translate(${(((v.x + 1) / 2) * width).toFixed(1)}px,${(((1 - v.y) / 2) * height).toFixed(1)}px) translate(-50%,-50%)`;
  };

  const frame = (dt: number) => {
    fit();
    clock += dt;
    moveOrders(dt);
    moveSparks(dt);
    const time = calm ? 0 : clock;
    const [from, to] = SHOTS[view.replay ? 5 : view.step];
    v.copy(from).sub(to).multiplyScalar(Math.max(1, 1.85 / camera.aspect)).add(to);
    if (view.replay && orbit) {
      if (!orbit.enabled) {
        orbit.enabled = true;
        orbit.target.copy(to);
        camera.position.copy(v);
      }
      orbit.update(dt);
    } else {
      if (orbit) orbit.enabled = false;
      v.x += Math.sin(time * 0.18) * 1.6;
      const jump = calm || !started;
      camera.position.lerp(v, jump ? 1 : 0.04);
      look.lerp(to, jump ? 1 : 0.05);
      started = true;
      camera.lookAt(look);
    }

    const { incident, reading, named } = view;
    const showFault = !!incident && view.showFault && view.t >= incident.injected;
    bolt.visible = faultRing.visible = showFault;
    if (incident && showFault) {
      const pair = BETWEEN[incident.name];
      const place = PLACES[incident.true_cause[0]];
      const [x, z] = pair ? ([0, 1].map((i) => (at(pair[0])[i] + at(pair[1])[i]) / 2) as Spot) : place.at;
      bolt.position.set(x, (pair ? 2 : place.high + 1.7) + Math.sin(time * 4) * 0.15, z);
      bolt.rotation.y = time * 1.6;
      faultRing.position.set(x, 0.12, z);
      faultRing.scale.setScalar((pair ? 0.8 : 1.5) * (1 + 0.14 * Math.sin(time * 4)));
    }
    mind.visible = beam.visible = !!reading;
    mindLabel.style.display = reading ? "" : "none";
    if (reading) {
      mind.rotation.y = time;
      mind.position.y = 7 + Math.sin(time * 1.5) * 0.2;
      v.set(at(reading)[0], PLACES[reading].high * 0.5, at(reading)[1]).sub(mind.position);
      beam.scale.y = v.length();
      beam.position.copy(mind.position).addScaledVector(v, 0.5);
      beam.quaternion.setFromUnitVectors(up, v.normalize());
    }
    const ringed = named && PLACES[named] ? named : null;
    namedRing.visible = !!ringed;
    if (ringed) {
      namedRing.position.set(at(ringed)[0], 0.2, at(ringed)[1]);
      namedRing.scale.setScalar(1.2 + 0.08 * Math.sin(time * 3));
    }
    for (const name in buildings) {
      const bump = (pulse[name] || 0) * 0.12;
      const alarm = view.alerts.has(name) ? Math.max(0, Math.sin(time * 6)) * 0.06 : 0;
      buildings[name].scale.set(1 + bump * 0.5, 1 + alarm + bump, 1 + bump * 0.5);
    }
    renderer.render(world, camera);
    for (const name in labels) {
      const place = PLACES[name];
      labels[name].className = `${view.alerts.has(name) ? "hit" : ""} ${ringed === name ? "named" : ""}`;
      v.set(place.at[0] + (name === "kafka" ? 4 : 0), place.high + 0.5, place.at[1]);
      pin(labels[name]);
    }
    v.copy(mind.position).y += 1.3;
    pin(mindLabel);
  };

  return {
    frame,
    dispose: () => {
      themeWatch.disconnect();
      darkMode.removeEventListener("change", theme);
      orbit?.dispose();
      renderer.dispose();
      tags.replaceChildren();
    },
  };
}
