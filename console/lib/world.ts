/**
 * The particle cloud behind the whole page. It is one cloud that takes a different shape in each
 * section, so the page reads as one world. Raw WebGL: a few thousand points, one draw call.
 */

export const SHAPES = ["hero", "story", "faults", "replay", "scorecard", "end"] as const;
export type Shape = (typeof SHAPES)[number];

// Where the cloud sits on screen in each section, and how bright it is. x and y run from -1 to 1.
const PLACE: Record<Shape, { x: number; y: number; scale: number; glow: number }> = {
  hero: { x: 0, y: 0.02, scale: 1, glow: 1 },
  story: { x: -0.86, y: -0.55, scale: 0.42, glow: 0.4 },
  faults: { x: 0, y: -0.3, scale: 1.4, glow: 0.5 },
  replay: { x: 0.55, y: 0.35, scale: 0.75, glow: 0.4 },
  scorecard: { x: 0, y: 0.1, scale: 1.1, glow: 0.5 },
  end: { x: 0, y: 0.18, scale: 1, glow: 1.1 },
};

const VERTEX = `
attribute vec3 a0, a1, a2, a3, a4, a5;
attribute vec2 seed;
uniform vec3 w0, w1;
uniform float time, size, spin, swirl, aspect, scale;
uniform vec2 mouse, center;
varying float tone, fade;
void main() {
  vec3 p = a0 * w0.x + a1 * w0.y + a2 * w0.z + a3 * w1.x + a4 * w1.y + a5 * w1.z;
  // Every particle drifts a little on its own, so the cloud breathes.
  p += 0.035 * vec3(sin(time * 0.7 + seed.x * 40.0), cos(time * 0.6 + seed.y * 40.0), sin(time * 0.5 + seed.x * 17.0));
  float a = spin + swirl * length(p.xz) * 0.6;
  p.xz = mat2(cos(a), -sin(a), sin(a), cos(a)) * p.xz;
  float t = 0.35 + mouse.y * 0.2;
  p.yz = mat2(cos(t), -sin(t), sin(t), cos(t)) * p.yz;
  p.x += mouse.x * 0.12;
  float depth = 3.6 - p.z;
  vec2 screen = p.xy * scale * 1.9 / depth;
  gl_Position = vec4(screen.x / aspect + center.x, screen.y + center.y, 0.0, 1.0);
  gl_PointSize = size * (0.6 + seed.y) * 3.2 / depth;
  tone = seed.x;
  fade = clamp(1.6 - depth * 0.28, 0.25, 1.0);
}`;

const FRAGMENT = `
precision mediump float;
uniform float glow;
varying float tone, fade;
void main() {
  vec2 c = gl_PointCoord - 0.5;
  float d = dot(c, c);
  if (d > 0.25) discard;
  float soft = exp(-d * 16.0);
  vec3 violet = vec3(0.62, 0.38, 1.0);
  vec3 gold = vec3(1.0, 0.76, 0.3);
  vec3 color = mix(violet, gold, step(0.82, tone));
  gl_FragColor = vec4(color * soft * glow * fade, soft * glow * fade);
}`;

function shapes(count: number): Float32Array[] {
  const out = SHAPES.map(() => new Float32Array(count * 3));
  const golden = Math.PI * (3 - Math.sqrt(5));
  for (let i = 0; i < count; i++) {
    const r = Math.random;
    const k = i / count;
    const put = (shape: number, x: number, y: number, z: number) => out[shape].set([x, y, z], i * 3);
    // hero: a sphere with a soft shell.
    const y = 1 - 2 * k;
    const ring = Math.sqrt(1 - y * y);
    const shell = 1 + (r() - 0.5) * 0.12;
    put(0, Math.cos(i * golden) * ring * shell, y * shell, Math.sin(i * golden) * ring * shell);
    // story: a flat grid, like the ground under the town.
    const side = Math.ceil(Math.sqrt(count));
    put(1, ((i % side) / side - 0.5) * 3.4, -0.5 + (r() - 0.5) * 0.03, (Math.floor(i / side) / side - 0.5) * 3.4);
    // faults: a wide storm.
    const arm = r() * Math.PI * 2;
    const reach = Math.pow(r(), 0.6) * 2.2;
    put(2, Math.cos(arm + reach * 1.6) * reach, (r() - 0.5) * 0.9, Math.sin(arm + reach * 1.6) * reach);
    // replay: a ring.
    const around = k * Math.PI * 2 * 7;
    const tube = 0.12 * Math.sqrt(r());
    const turn = r() * Math.PI * 2;
    put(3, Math.cos(around) * (1.25 + tube * Math.cos(turn)), tube * Math.sin(turn), Math.sin(around) * (1.25 + tube * Math.cos(turn)));
    // scorecard: three orbits, one for each ring on the scorecard.
    const orbit = i % 3;
    const angle = r() * Math.PI * 2;
    const radius = 0.7 + orbit * 0.35;
    const tilt = (orbit - 1) * 0.7;
    const ox = Math.cos(angle) * radius;
    const oz = Math.sin(angle) * radius;
    put(4, ox, oz * Math.sin(tilt), oz * Math.cos(tilt));
    // end: everything falls into one bright point, with a few sparks left around it.
    const spark = r() < 0.12 ? 0.7 + r() * 0.8 : 0.06 * r();
    const sa = r() * Math.PI * 2;
    const sb = Math.acos(2 * r() - 1);
    put(5, Math.sin(sb) * Math.cos(sa) * spark, Math.cos(sb) * spark, Math.sin(sb) * Math.sin(sa) * spark);
  }
  return out;
}

export type World = { frame: (dt: number, section: Shape, mouse: [number, number], velocity: number) => void; dispose: () => void };

export function createWorld(canvas: HTMLCanvasElement, phone: boolean, calm: boolean): World | null {
  const gl = canvas.getContext("webgl", { alpha: true, antialias: false, premultipliedAlpha: true });
  if (!gl) return null;
  const compile = (type: number, source: string) => {
    const shader = gl.createShader(type)!;
    gl.shaderSource(shader, source);
    gl.compileShader(shader);
    if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(shader) ?? "shader");
    return shader;
  };
  const program = gl.createProgram()!;
  gl.attachShader(program, compile(gl.VERTEX_SHADER, VERTEX));
  gl.attachShader(program, compile(gl.FRAGMENT_SHADER, FRAGMENT));
  gl.linkProgram(program);
  gl.useProgram(program);

  const count = phone ? 1100 : 3200;
  const buffers: WebGLBuffer[] = [];
  const attribute = (name: string, data: Float32Array, size: number) => {
    const buffer = gl.createBuffer()!;
    buffers.push(buffer);
    gl.bindBuffer(gl.ARRAY_BUFFER, buffer);
    gl.bufferData(gl.ARRAY_BUFFER, data, gl.STATIC_DRAW);
    const at = gl.getAttribLocation(program, name);
    gl.enableVertexAttribArray(at);
    gl.vertexAttribPointer(at, size, gl.FLOAT, false, 0, 0);
  };
  shapes(count).forEach((data, i) => attribute(`a${i}`, data, 3));
  attribute("seed", Float32Array.from({ length: count * 2 }, Math.random), 2);
  const u = (name: string) => gl.getUniformLocation(program, name);
  const [w0, w1, time, size, spin, swirl, aspect, scale, mouse, center, glow] = [
    "w0", "w1", "time", "size", "spin", "swirl", "aspect", "scale", "mouse", "center", "glow",
  ].map(u);
  gl.enable(gl.BLEND);
  gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);

  const weights = SHAPES.map((s) => (s === "hero" ? 1 : 0));
  const place = { ...PLACE.hero };
  const look = [0, 0];
  let clock = 0;
  let turn = 0;
  let twist = 0;
  let width = 0;
  let height = 0;

  const frame = (dt: number, section: Shape, pointer: [number, number], velocity: number) => {
    const ratio = Math.min(1.5, devicePixelRatio);
    const w = Math.round(canvas.clientWidth * ratio);
    const h = Math.round(canvas.clientHeight * ratio);
    if (w !== width || h !== height) {
      canvas.width = width = w;
      canvas.height = height = h;
      gl.viewport(0, 0, w, h);
    }
    // calm: jump straight to the shape, with no drift or spin.
    const ease = calm ? 1 : 1 - Math.exp(-dt * 2.4);
    SHAPES.forEach((shape, i) => (weights[i] += ((shape === section ? 1 : 0) - weights[i]) * ease));
    const target = PLACE[section];
    for (const key of ["x", "y", "scale", "glow"] as const) place[key] += (target[key] - place[key]) * ease;
    look[0] += (pointer[0] - look[0]) * Math.min(1, dt * 3);
    look[1] += (pointer[1] - look[1]) * Math.min(1, dt * 3);
    if (!calm) {
      clock += dt;
      turn += dt * (0.08 + Math.min(1.2, Math.abs(velocity) * 0.02));
      twist += (Math.max(-1, Math.min(1, velocity * 0.03)) - twist) * Math.min(1, dt * 4);
    }
    gl.uniform3f(w0, weights[0], weights[1], weights[2]);
    gl.uniform3f(w1, weights[3], weights[4], weights[5]);
    gl.uniform1f(time, clock);
    gl.uniform1f(size, (phone ? 9 : 11) * ratio);
    gl.uniform1f(spin, turn);
    gl.uniform1f(swirl, twist);
    gl.uniform1f(aspect, w / h);
    gl.uniform1f(scale, place.scale * (phone ? 0.75 : 1));
    gl.uniform2f(mouse, calm ? 0 : look[0], calm ? 0 : look[1]);
    gl.uniform2f(center, phone ? 0 : place.x, place.y);
    gl.uniform1f(glow, place.glow * (phone ? 0.55 : 0.8));
    gl.clearColor(0, 0, 0, 0);
    gl.clear(gl.COLOR_BUFFER_BIT);
    gl.drawArrays(gl.POINTS, 0, count);
  };

  return {
    frame,
    // The context is left alone on purpose: React mounts twice in development and would blank it.
    dispose: () => {
      buffers.forEach((buffer) => gl.deleteBuffer(buffer));
      gl.deleteProgram(program);
    },
  };
}
