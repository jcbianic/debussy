<script setup lang="ts">
// The canvas under the network (card 671): beams and wakes at rest, balls with their trail and waves. It draws what boardDaySparks
// says, in the frames of the stage (`paint`); without a canvas it does nothing.
import type { DayNet } from "../../utils/boardDay";
import type { Sky, Spark } from "../../utils/boardDaySparks";

const props = defineProps<{ net: DayNet; i: number; width: number; height: number; narrow: boolean; calm: boolean; focus: string | null; speed?: number; spot: (id: string) => { x: number; y: number } | undefined }>();
const emit = defineEmits<{ wake: [] }>();

const canvas = ref<HTMLCanvasElement | null>(null);
let sky: Sky | null = null, shown = -1;
let balls: (Spark & { t0?: number })[] = [], waves: { id: string; hue: string; big: boolean; t0?: number }[] = [];

const stays = computed(() => ({ beams: dayBeams(props.net, props.i), wakes: dayWakes(props.net, props.i) }));
const looked = computed(() => (props.focus ? dayLinks(props.net, props.i, props.focus) : []));

// A canvas reads no CSS variable and a palette may write any colour: each token is painted into one pixel and read back.
const TOKENS: Record<string, string> = { human: "--sk-human", ink: "--sk-ink", gone: "--sk-ink3", ink3: "--sk-ink3" };
const inks = new Map<string, string>();
function ink(hue: string, alpha: number) {
  let rgb = inks.get(hue);
  if (!rgb) {
    const probe = document.createElement("canvas").getContext("2d", { willReadFrequently: true })!;
    probe.fillStyle = getComputedStyle(canvas.value!).getPropertyValue(TOKENS[hue] ?? `--sk-tint-${hue}`).trim();
    probe.fillRect(0, 0, 1, 1);
    inks.set(hue, (rgb = [...probe.getImageData(0, 0, 1, 1).data].slice(0, 3).join(" ")));
  }
  return `rgb(${rgb} / ${alpha.toFixed(3)})`;
}

type Point = { x: number; y: number };
const bend = (a: Point, b: Point): Point => ({ x: (a.x + b.x) / 2 - (b.y - a.y) * 0.16, y: (a.y + b.y) / 2 + (b.x - a.x) * 0.16 });
const along = (a: Point, c: Point, b: Point, t: number): [number, number] => {
  const u = 1 - t;
  return [u * u * a.x + 2 * u * t * c.x + t * t * b.x, u * u * a.y + 2 * u * t * c.y + t * t * b.y];
};

/** One frame; says whether a ball or a wave is still moving. */
function paint(now: number): boolean {
  const el = canvas.value, pen = el?.getContext("2d");
  if (!el || !pen) return false;
  const dpr = Math.min(2, devicePixelRatio || 1), w = Math.round(props.width * dpr), h = Math.round(props.height * dpr);
  if (el.width !== w || el.height !== h) { el.width = w; el.height = h; }
  pen.setTransform(dpr, 0, 0, dpr, 0, 0);
  pen.clearRect(0, 0, props.width, props.height);
  pen.lineCap = "round";
  const disc = (x: number, y: number, r: number) => { pen.beginPath(); pen.arc(x, y, r, 0, 7); };

  // what stays: beams and wakes, thinned towards where they left; looked at, a node shows its own links alone
  const stroke = (from: string, to: string, hue: string, alpha: number, width: number, tail: number) => {
    const a = props.spot(from), b = props.spot(to);
    if (!a || !b) return;
    const c = bend(a, b), shade = pen.createLinearGradient(a.x, a.y, b.x, b.y);
    shade.addColorStop(0, ink(hue, tail)); shade.addColorStop(1, ink(hue, alpha));
    pen.strokeStyle = shade; pen.lineWidth = width;
    pen.beginPath(); pen.moveTo(a.x, a.y); pen.quadraticCurveTo(c.x, c.y, b.x, b.y); pen.stroke();
  };
  if (props.focus) for (const [a, b, hue] of looked.value) stroke(a, b, hue, 0.7, 1.5, 0);
  else {
    for (const l of stays.value.beams) stroke(l.a, l.b, l.hue, l.alpha, l.width, l.alpha * 0.35);
    // a wake shows once its ball has landed
    const flying = new Set(balls.filter((s) => s.lands).map((s) => `${s.a}>${s.b}`));
    for (const l of stays.value.wakes) if (!flying.has(`${l.a}>${l.b}`)) stroke(l.a, l.b, l.hue, l.alpha, l.width, 0);
  }

  balls = balls.filter((s) => {
    const t = (now - (s.t0 ??= now + s.delay)) / s.dur;
    if (t < 0) return true;
    if (t >= 1) {
      if (s.lands) waves.push({ id: s.b, hue: s.hue, big: false, t0: now });
      return false;
    }
    const a = props.spot(s.a), b = props.spot(s.b);
    if (!a || !b) return true;
    const dim = props.focus && !s.path.includes(props.focus) ? 0.1 : 1, c = bend(a, b), head = easeOut(t), tail = easeOut(Math.max(0, t - 0.3));
    const [x, y] = along(a, c, b, head), from = along(a, c, b, tail);
    // the trail: one tapered shape, fading towards its back
    const left: number[] = [], right: number[] = [];
    let prev = from;
    for (let k = 1; k <= 11; k++) {
      const z = along(a, c, b, tail + ((head - tail) * k) / 11), dx = z[0] - prev[0], dy = z[1] - prev[1], m = Math.hypot(dx, dy) || 1, v = (s.r * 0.85 * k) / 11;
      left.push(z[0] - (dy / m) * v, z[1] + (dx / m) * v); right.push(z[0] + (dy / m) * v, z[1] - (dx / m) * v); prev = z;
    }
    const shade = pen.createLinearGradient(from[0], from[1], x, y);
    shade.addColorStop(0, ink(s.hue, 0)); shade.addColorStop(1, ink(s.hue, 0.8 * dim));
    pen.fillStyle = shade; pen.beginPath(); pen.moveTo(...from);
    for (let k = 0; k < left.length; k += 2) pen.lineTo(left[k]!, left[k + 1]!);
    for (let k = right.length - 2; k >= 0; k -= 2) pen.lineTo(right[k]!, right[k + 1]!);
    pen.fill();
    pen.fillStyle = ink(s.hue, 0.26 * dim); disc(x, y, s.r * 2.1); pen.fill();
    pen.fillStyle = ink(s.hue, dim); disc(x, y, s.r); pen.fill();
    return true;
  });

  // where it lands, two waves; around a Director who acts, three large ones
  waves = waves.filter((v) => {
    const p = props.spot(v.id), t = (now - (v.t0 ??= now)) / (v.big ? 1150 : 620);
    if (!p || t >= 1) return false;
    for (const d of v.big ? [0, 0.2, 0.4] : WAVE_DELAYS) {
      const u = v.big ? (t - d) / 0.6 : t - d;
      if (u <= 0 || u >= 1) continue;
      pen.strokeStyle = ink(v.hue, (v.big ? 0.85 : 0.7) * (1 - u));
      pen.lineWidth = v.big ? 3 - 2 * u : 1.6;
      disc(p.x, p.y, v.big ? (props.narrow ? 20 : 29) + (props.narrow ? 26 : 40) * easeOut(u) : 6 + 20 * easeOut(u));
      pen.stroke();
    }
    return true;
  });
  return balls.length > 0 || waves.length > 0;
}
defineExpose({ paint });

// Painted now too: under reduced motion no frame is asked for.
const redraw = () => { paint(performance.now()); emit("wake"); };

function fire() {
  if (sky && (sky.day !== props.net.day || props.i < shown || props.i - shown > 1)) { sky = null; balls = []; waves = []; }   // a jump or a step back: nothing carries over
  shown = props.i;
  const got = dayFire(props.net, props.i, sky, { flying: balls.length, narrow: props.narrow, calm: props.calm, speed: props.speed });
  sky = got.sky;
  balls.push(...got.sparks);
  const act = dayActing(props.net, props.i);
  if (act && got.sparks.some((s) => s.path[0] === act.id)) waves.push({ id: act.id, hue: "human", big: true });
  redraw();
}
watch(() => [props.net, props.i] as const, fire, { flush: "post" });
watch(() => [props.focus, props.width, props.height] as const, redraw, { flush: "post" });

let theme: MutationObserver | undefined;
onMounted(() => {
  if (typeof MutationObserver === "function") { theme = new MutationObserver(() => { inks.clear(); redraw(); }); theme.observe(document.documentElement, { attributes: true }); }
  fire();
});
onBeforeUnmount(() => theme?.disconnect());
</script>

<template>
  <canvas ref="canvas" class="day-net__sky" aria-hidden="true" />
</template>
