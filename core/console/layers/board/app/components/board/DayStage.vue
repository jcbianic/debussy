<script setup lang="ts">
// The network of a day at its minute `i` (card 671). Vue makes and removes the nodes; the frame loop moves them, writing their
// attributes through references, never through a reactive state; at rest nothing runs.
import type { DirectorSpeaker } from "~/utils/persona";
import type { JournalLine } from "~/utils/journal";
import type { DayNet, DayNode } from "../../utils/boardDay";
import type { DayPoint } from "../../utils/boardDayPlace";

const props = withDefaults(defineProps<{ net: DayNet; i: number; day: string; director: DirectorSpeaker | null; selected?: string | null; reduced?: boolean; speed?: number; quick?: boolean; latest?: string }>(), { selected: null, reduced: undefined, speed: 1, quick: false, latest: "" });
const emit = defineEmits<{ select: [id: string | null]; day: [day: string] }>();
const { t } = useI18n();
const tongue = useTongue();
const VERB: Record<string, Parameters<typeof tongue.value.label>[0]> = {
  judges: tk("board.network.act.judges"), answers: tk("board.network.act.answers"), says: tk("board.network.act.says"), opens: tk("board.network.act.opens"),
  moves: tk("board.network.act.moves"), asks: tk("board.network.act.asks"), edits: tk("board.network.act.edits"), acts: tk("board.network.act.acts"),
};
const KIND = { c: tk("board.network.kind.c"), f: tk("board.network.kind.f"), r: tk("board.network.kind.r"), a: tk("board.network.kind.a"), s: tk("board.network.kind.s"), m: tk("board.network.kind.m") };

const stage = ref<HTMLElement | null>(null);
const width = useWidth(stage);
const box = computed(() => ({ width: width.value, height: (width.value && stage.value?.clientHeight) || 640 }));

const net = computed(() => dayWords(props.net, t));
const frame = computed(() => dayFrame(net.value, props.i));
const place = computed(() => (width.value ? placeAt(net.value, props.i, box.value) : null));
const pen = typeof document === "undefined" ? null : document.createElement("canvas").getContext("2d");
function measure(text: string, px: number) {
  if (!pen) return text.length * px * 0.55;
  pen.font = `600 ${px}px ${stage.value ? getComputedStyle(stage.value).fontFamily : "sans-serif"}`;
  return pen.measureText(text).width;
}

// What is looked at, under the pointer first, then chosen: its links stay, the rest dims.
const hover = ref<string | null>(null);
const focus = computed(() => hover.value ?? (net.value.nodes.some((n) => n.id === props.selected && n.born <= props.i) ? props.selected : null));
const near = computed(() => new Set(focus.value ? [focus.value, ...dayLinks(net.value, props.i, focus.value).flatMap(([a, b]) => [a, b])] : []));
const act = computed(() => {
  const found = dayActing(net.value, props.i);
  if (!found) return null;
  const text = tongue.value.label(VERB[found.act]!);
  return { ...found, text, icon: journalLineIcon({ kind: "", role: found.act as JournalLine["role"] }), w: measure(text, 11.5) + 31 };
});
const names = computed(() => (place.value ? labelsAt(net.value, place.value, frame.value, box.value, measure, { on: focus.value, near: near.value, act: act.value }) : {}));

// A face that does not load gives way to the initial.
const failed = reactive(new Set<string>());
const face = (n: DayNode) => {
  const url = dayFace(n, props.director);
  return failed.has(url) ? "" : url;
};

const hues = computed(() => new Map(net.value.groups.map((g) => [g.id, g.hue])));
const nodes = computed(() => net.value.nodes.filter((n) => place.value?.pos[n.id]).map((n) => ({
  ...n, hue: hues.value.get(n.group), face: face(n), lit: frame.value.lit.has(n.id), done: frame.value.done.has(n.id),
  size: n.type === "a" ? 1 : dotScale(n.type, frame.value.count[n.id] ?? 1, place.value!), label: names.value[n.id], text: dayName(n), acting: act.value?.id === n.id, near: near.value.has(n.id),
  aria: [n.director ? t("shell.director.name") : tongue.value.label(KIND[n.type]), n.director && n.name === t("shell.director.name") ? "" : n.name, n.type === "c" ? n.title : "", act.value?.id === n.id ? act.value.text : ""].filter(Boolean).join(" "),
})));
const agents = computed(() => nodes.value.filter((n) => n.type === "a").sort((a, b) => Number(a.acting) - Number(b.acting)));   // the one acting is drawn over its neighbours
const groups = computed(() => net.value.groups.filter((g) => place.value?.groups[g.id]).map((g) => ({ ...g, n: place.value!.groups[g.id]!.n, named: !!names.value[g.id] })));

/** Where each node and group is drawn now: position, speed, scale; a group's radius and the place of its name from its centre. */
interface Pose extends DayPoint { vx: number; vy: number; s: number; R: number; lx: number; ly: number }
const poses = new Map<string, Pose>(), drawn = new Map<string, Element>();
const targets = () => {
  const p = place.value!;
  return Object.entries(p.pos).filter(([id]) => id !== "*").map(([id, to]) => ({ id, to, R: p.groups[id]?.R ?? 0, group: id in p.groups, at: names.value[id] ?? { x: 0, y: 0 } }));
};
function paint(id: string) {
  const el = drawn.get(id), of = id.replace(/^(name|say):/, ""), p = poses.get(of);
  if (!el || !p) return;
  if (id.startsWith("say:")) { const at = names.value[of] ?? { x: 0, y: 0 }; el.setAttribute("transform", `translate(${(p.x + at.x).toFixed(1)} ${(p.y + at.y).toFixed(1)})`); }
  else if (id.startsWith("name:")) { el.setAttribute("x", (p.x + p.lx).toFixed(1)); el.setAttribute("y", (p.y + p.ly + 4.4).toFixed(1)); }
  else el.setAttribute("transform", `translate(${p.x.toFixed(1)} ${p.y.toFixed(1)}) scale(${p.s.toFixed(2)})`);
}
const sky = ref<{ paint: (now: number) => boolean } | null>(null);
const spot = (id: string) => (id === "*" ? place.value?.pos["*"] : poses.get(id));
const hold = (id: string) => (el: unknown) => { if (el) { drawn.set(id, el as Element); paint(id); } else drawn.delete(id); };

const QUICK = 4;   // times faster after a jump by the hand: in its place within .2 s
/** One frame of the glide: each towards its place, the radius and the name of a group after it; says whether something still moves. */
const { kick, calm } = useFrames((now, frame) => {
  if (!place.value) return false;
  let busy = false;
  const dt = frame * (props.quick ? QUICK : 1);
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
    paint(`say:${id}`);
  }
  return sky.value?.paint(now) || busy;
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

/** The node nearest the pointer, within `max` px; a face is easier to reach than a dot. */
function nearest(e: MouseEvent, max: number): string | null {
  const at = (e.currentTarget as Element).getBoundingClientRect();
  let best: string | null = null;
  for (const n of nodes.value) {
    const p = poses.get(n.id), d = p ? Math.hypot(p.x - (e.clientX - at.left), p.y - (e.clientY - at.top)) - (n.type === "a" ? 10 : 0) : max;
    if (d < max) { max = d; best = n.id; }
  }
  return best;
}
function pick(id: string | null) {
  hover.value = null;
  emit("select", id === props.selected ? null : id);
}
function click(e: MouseEvent) {
  const id = nearest(e, 24);
  if (id) { rover.value = id; (drawn.get(id) as SVGElement | undefined)?.focus({ preventScroll: true }); }
  pick(id);
}
function over(e: PointerEvent) { if (e.pointerType !== "touch") hover.value = nearest(e, 13); }

// One tab stop: left and right within a group, up and down from one group to the next, Enter chooses (ADR 0031: the scene's keys, no other).
const rover = ref("");
const stop = computed(() => (nodes.value.some((n) => n.id === rover.value) ? rover.value : (agents.value[0] ?? nodes.value[0])?.id));
function key(e: KeyboardEvent) {
  const cur = nodes.value.find((n) => n.id === (e.target as Element).getAttribute("data-node"));
  if (e.key === "Escape") return emit("select", null);
  if (!cur) return;
  if (e.key === "Enter") { e.preventDefault(); return pick(cur.id); }
  const h = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0, v = e.key === "ArrowDown" ? 1 : e.key === "ArrowUp" ? -1 : 0;
  if (!h && !v) return;
  e.preventDefault();
  const groupsOf = ["a", ...dayGroups(net.value)].filter((g) => nodes.value.some((n) => n.group === g)), mine = nodes.value.filter((n) => n.group === cur.group);
  const next = h ? mine[(mine.indexOf(cur) + h + mine.length) % mine.length]! : nodes.value.find((n) => n.group === groupsOf[(groupsOf.indexOf(cur.group) + v + groupsOf.length) % groupsOf.length])!;
  rover.value = next.id;
  (drawn.get(next.id) as SVGElement | undefined)?.focus({ preventScroll: true });
}
const keyboard = (e: FocusEvent) => { const el = e.target as Element; if (el.matches(":focus-visible")) hover.value = el.getAttribute("data-node"); };

const tip = computed(() => {
  const n = place.value && !place.value.narrow ? nodes.value.find((x) => x.id === hover.value) : undefined;
  if (!n) return null;
  const p = place.value!.pos[n.id]!, lines = frame.value.count[n.id] ?? 0;
  return {
    name: n.type === "c" ? `${n.name} · ${n.title}` : n.name, sub: `${lines} ${n.type === "s" || n.type === "m" ? t("board.network.facts.calls", lines) : t("board.network.facts.lines", lines)}`,
    style: { left: `${Math.max(6, Math.min(box.value.width - 246, p.x - 120))}px`, top: p.y > box.value.height / 2 ? `${p.y - 66}px` : `${p.y + 30}px` },
  };
});
</script>

<template>
  <div ref="stage" class="day-net" data-test="day-net">
    <div v-if="!net.nodes.length" class="day-net__empty" data-test="day-empty">
      <p>{{ t("board.network.empty", { day: dayLabel(day, 0, "UTC", tongue) }) }}</p>
      <button v-if="latest" type="button" class="day-net__go" @click="emit('day', latest)">{{ t("board.network.day.latest", { day: dayLabel(latest, 0, "UTC", tongue) }) }}</button>
    </div>
    <template v-else-if="place">
    <BoardDaySky ref="sky" :net="net" :i="i" :width="box.width" :height="box.height" :narrow="place.narrow" :calm="calm" :focus="focus" :spot="spot" :speed="speed" @wake="kick()" />
    <svg class="day-net__world" :viewBox="`0 0 ${box.width} ${box.height}`" role="group" :aria-label="t('board.network.label')" :data-narrow="place.narrow || undefined" :data-iso="focus ? '' : undefined"
      @pointermove="over" @pointerleave="hover = null" @click="click" @keydown="key" @focusin="keyboard" @focusout="hover = null">
      <text v-for="g in groups" :key="g.id" :ref="hold(`name:${g.id}`)" class="day-net__group" :data-group="g.id" :data-off="!g.named || undefined"><tspan>{{ g.name }}</tspan><tspan dx="5">{{ g.n }}</tspan></text>
      <g v-for="n in nodes.filter((x) => x.type !== 'a')" :key="n.id" :ref="hold(n.id)" class="day-net__node" :data-node="n.id" :data-type="n.type" :data-hue="n.hue" :data-lit="n.lit || undefined" role="button" :tabindex="stop === n.id ? 0 : -1" :aria-label="n.aria" :aria-pressed="selected === n.id" :data-near="n.near || undefined" :data-on="focus === n.id || undefined">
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
      <g v-for="n in agents" :key="n.id" :ref="hold(n.id)" class="day-net__node" :data-node="n.id" data-type="a" :data-director="n.director || undefined" :data-lit="n.lit || undefined" :data-act="n.acting || undefined" role="button" :tabindex="stop === n.id ? 0 : -1" :aria-label="n.aria" :aria-pressed="selected === n.id" :data-near="n.near || undefined" :data-on="focus === n.id || undefined">
        <g class="day-net__head">
        <circle v-if="n.director" class="day-net__ring2" :r="faceRadius(place.narrow) + 4" />
        <circle class="day-net__ring" :r="faceRadius(place.narrow)" />
        <image v-if="n.face" class="day-net__face" :href="n.face" :x="1.5 - faceRadius(place.narrow)" :y="1.5 - faceRadius(place.narrow)" :width="2 * faceRadius(place.narrow) - 3" :height="2 * faceRadius(place.narrow) - 3" preserveAspectRatio="xMidYMid slice" @error="failed.add(n.face)" />
        <text v-else class="day-net__initial" data-test="day-initial" y="4">{{ initialOf(n.name) }}</text>
        </g>
        <text v-if="n.label && !n.acting" class="day-net__label" data-test="day-label" :x="n.label.x.toFixed(1)" :y="(n.label.y + 4).toFixed(1)">{{ n.text }}</text>
      </g>
      <g v-if="act && place.pos[act.id]" :key="act.id" :ref="hold(`say:${act.id}`)" class="day-net__say" data-test="day-say">
        <rect :x="-act.w / 2" y="-9" :width="act.w" height="18" rx="9" />
        <foreignObject :x="8 - act.w / 2" y="-5.5" width="11" height="11"><UIcon :name="act.icon" class="day-net__verb" aria-hidden="true" /></foreignObject>
        <text x="8" y="4">{{ act.text }}</text>
      </g>
    </svg>
    <div v-if="tip" class="day-net__tip" :style="tip.style"><b>{{ tip.name }}</b><span>{{ tip.sub }}</span></div>
    </template>
  </div>
</template>
