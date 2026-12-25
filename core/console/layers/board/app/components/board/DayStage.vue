<script setup lang="ts">
// The network of a day at its minute `i` (card 671). Vue makes and removes the nodes; the frame loop moves them, writing their
// attributes through references, never through a reactive state; at rest nothing runs.
import type { DirectorSpeaker } from "~/utils/persona";
import type { DayNet, DayNode } from "../../utils/boardDay";
import type { DayPoint } from "../../utils/boardDayPlace";

const props = withDefaults(defineProps<{ net: DayNet; i: number; day: string; director: DirectorSpeaker | null; reduced?: boolean }>(), { reduced: undefined });
const { t } = useI18n();
const tongue = useTongue();

const stage = ref<HTMLElement | null>(null);
const width = useWidth(stage);
const box = computed(() => ({ width: width.value, height: (width.value && stage.value?.clientHeight) || 640 }));

// What the console says of a Director or of a card without a board, in the reader's language.
const net = computed<DayNet>(() => ({
  ...props.net,
  nodes: props.net.nodes.map((n) => (n.director && n.name === n.actor ? { ...n, name: t("shell.director.name") } : n)),
  groups: props.net.groups.map((g) => ({ ...g, name: g.type === "f" ? t("board.network.artifacts") : g.type === "r" ? t("board.network.repositories") : g.name || t("board.network.noBoard") })),
}));
const frame = computed(() => dayFrame(net.value, props.i));
const place = computed(() => (width.value ? placeAt(net.value, props.i, box.value) : null));
const pen = typeof document === "undefined" ? null : document.createElement("canvas").getContext("2d");
const measure = (text: string, px: number) => {
  if (!pen) return text.length * px * 0.55;
  pen.font = `600 ${px}px ${stage.value ? getComputedStyle(stage.value).fontFamily : "sans-serif"}`;
  return pen.measureText(text).width;
};
const names = computed(() => (place.value ? labelsAt(net.value, place.value, frame.value, box.value, measure) : {}));

// A face that does not load gives way to the initial.
const failed = reactive(new Set<string>());
const face = (n: DayNode) => {
  const mine = n.actor === props.director?.key || !n.actor.includes(":");
  const url = n.director ? (mine && props.director?.has_avatar ? "/api/director/avatar" : "") : n.face ? agentFaceUrl(n.face) : "";
  return failed.has(url) ? "" : url;
};

const hues = computed(() => new Map(net.value.groups.map((g) => [g.id, g.hue])));
const nodes = computed(() => net.value.nodes.filter((n) => place.value?.pos[n.id]).map((n) => ({
  ...n, hue: hues.value.get(n.group), face: face(n), lit: frame.value.lit.has(n.id), done: frame.value.done.has(n.id),
  size: n.type === "a" ? 1 : dotScale(n.type, frame.value.count[n.id] ?? 1, place.value!), label: names.value[n.id], text: dayName(n),
})));
const groups = computed(() => net.value.groups.filter((g) => place.value?.groups[g.id]).map((g) => ({ ...g, n: place.value!.groups[g.id]!.n, named: !!names.value[g.id] })));

/** Where each node and group is drawn now: position, speed, scale; a group's radius and the place of its name from its centre. */
interface Pose extends DayPoint { vx: number; vy: number; s: number; R: number; lx: number; ly: number }
const poses = new Map<string, Pose>(), drawn = new Map<string, Element>();
const targets = () => {
  const p = place.value!;
  return Object.entries(p.pos).filter(([id]) => id !== "*").map(([id, to]) => ({ id, to, R: p.groups[id]?.R ?? 0, group: id in p.groups, at: names.value[id] ?? { x: 0, y: 0 } }));
};
function paint(id: string) {
  const el = drawn.get(id), p = poses.get(id.replace(/^name:/, ""));
  if (!el || !p) return;
  if (id.startsWith("name:")) { el.setAttribute("x", (p.x + p.lx).toFixed(1)); el.setAttribute("y", (p.y + p.ly + 4.4).toFixed(1)); }
  else el.setAttribute("transform", `translate(${p.x.toFixed(1)} ${p.y.toFixed(1)}) scale(${p.s.toFixed(2)})`);
}
const hold = (id: string) => (el: unknown) => { if (el) { drawn.set(id, el as Element); paint(id); } else drawn.delete(id); };

/** One frame of the glide: each towards its place, the radius and the name of a group after it; says whether something still moves. */
const { kick, calm } = useFrames((_now, dt) => {
  if (!place.value) return false;
  let busy = false;
  const ease = (from: number, to: number, tau: number, near: number) => (Math.abs(to - from) > near ? ((busy = true), from + (to - from) * (1 - Math.exp(-dt / tau))) : to);
  for (const { id, to, R, group, at } of targets()) {
    const p = poses.get(id);
    if (!p) continue;
    if (Math.abs(p.x - to.x) + Math.abs(p.y - to.y) > 0.2 || Math.abs(p.vx) + Math.abs(p.vy) > 0.004) {
      [p.x, p.vx] = springStep(p.x, p.vx, to.x, dt);
      [p.y, p.vy] = springStep(p.y, p.vy, to.y, dt);
      busy = true;
    } else Object.assign(p, { x: to.x, y: to.y, vx: 0, vy: 0 });
    p.s = ease(p.s, 1, 150, 0.01);
    if (group) { p.R = ease(p.R, R, 210, 0.15); p.lx = ease(p.lx, at.x, 210, 0.3); p.ly = ease(p.ly, at.y, 210, 0.3); paint(`name:${id}`); }
    else paint(id);
  }
  return busy;
}, { reduced: () => props.reduced });

let drawnOf = "";
watch([place, names], () => {
  if (!place.value) return;
  const of = `${props.day}|${box.value.width}|${box.value.height}`;
  if (of !== drawnOf || calm.value) poses.clear();   // the first drawing, another day, another box: nothing glides there
  const fresh = !poses.size;
  drawnOf = of;
  const wanted = targets(), ids = new Set(wanted.map((w) => w.id));
  for (const id of [...poses.keys()]) if (!ids.has(id)) poses.delete(id);
  for (const { id, to, R, group, at } of wanted) {
    if (poses.has(id)) continue;
    const from = group ? undefined : net.value.nodes.find((n) => n.id === id)?.from;
    const born = fresh ? to : (from && poses.get(from)) || place.value.pos["*"]!;   // born where its creator stands
    poses.set(id, { x: born.x, y: born.y, vx: 0, vy: 0, s: fresh || group ? 1 : 0, R: fresh ? R : 0, lx: at.x, ly: at.y });
  }
  for (const id of drawn.keys()) paint(id);
  if (!fresh) kick();
}, { immediate: true });
</script>

<template>
  <div ref="stage" class="day-net" data-test="day-net">
    <p v-if="!net.nodes.length" class="day-net__empty" data-test="day-empty">{{ t("board.network.empty", { day: dayLabel(day, 0, "UTC", tongue) }) }}</p>
    <svg v-else-if="place" class="day-net__world" :viewBox="`0 0 ${box.width} ${box.height}`" role="group" :aria-label="t('board.network.label')" :data-narrow="place.narrow || undefined">
      <text v-for="g in groups" :key="g.id" :ref="hold(`name:${g.id}`)" class="day-net__group" :data-group="g.id" :data-off="!g.named || undefined"><tspan>{{ g.name }}</tspan><tspan dx="5">{{ g.n }}</tspan></text>
      <g v-for="n in nodes.filter((x) => x.type !== 'a')" :key="n.id" :ref="hold(n.id)" class="day-net__node" :data-node="n.id" :data-type="n.type" :data-hue="n.hue" :data-lit="n.lit || undefined">
        <title v-if="n.type === 'c'">{{ n.title }}</title>
        <g :transform="`scale(${n.size.toFixed(2)})`"><circle class="day-net__dot" r="5" /><path v-if="n.done" class="day-net__tick" d="M-3 0L-1 2.2L3.2-2.2" /></g>
        <text v-if="n.label" class="day-net__label" data-test="day-label" :x="n.label.x.toFixed(1)" :y="(n.label.y + 3.7).toFixed(1)">{{ n.text }}</text>
      </g>
      <g class="day-net__core" :data-lit="frame.lit.has('*') || undefined" :transform="`translate(${place.pos['*']!.x} ${place.pos['*']!.y}) scale(${(coreRadius(place.narrow) / 26).toFixed(2)})`">
        <circle class="day-net__disc" r="26" />
        <g class="day-net__moon" transform="scale(0.42) translate(-48 -46)">
          <path d="M31.23 8.74A18 18 0 1 1 31.23 39.26A15.4 15.4 0 0 0 31.23 8.74Z" transform="translate(3 -3)" />
          <rect class="day-net__rule" x="3" y="45.5" width="90" height="3" rx="1.5" /><rect x="29" y="55" width="38" height="5" rx="2" /><rect x="35" y="63" width="26" height="5" rx="2" /><rect x="41" y="71" width="14" height="4" rx="2" />
        </g>
      </g>
      <g v-for="n in nodes.filter((x) => x.type === 'a')" :key="n.id" :ref="hold(n.id)" class="day-net__node" :data-node="n.id" data-type="a" :data-director="n.director || undefined" :data-lit="n.lit || undefined">
        <title>{{ n.name }}</title>
        <circle class="day-net__ring" :r="faceRadius(place.narrow)" />
        <image v-if="n.face" class="day-net__face" :href="n.face" :x="1.5 - faceRadius(place.narrow)" :y="1.5 - faceRadius(place.narrow)" :width="2 * faceRadius(place.narrow) - 3" :height="2 * faceRadius(place.narrow) - 3" preserveAspectRatio="xMidYMid slice" @error="failed.add(n.face)" />
        <text v-else class="day-net__initial" data-test="day-initial" y="4">{{ initialOf(n.name) }}</text>
        <text v-if="n.label" class="day-net__label" data-test="day-label" :x="n.label.x.toFixed(1)" :y="(n.label.y + 4).toFixed(1)">{{ n.text }}</text>
      </g>
    </svg>
  </div>
</template>
