<script setup lang="ts">
// Courbes par jour en SVG à la main (une courbe par série), points finaux marqués, info-bulle au survol.
type Col = { label: string; title?: string; vals: Record<string, number> };
type Series = { key: string; name: string; color: string };
const props = withDefaults(defineProps<{ cols: Col[]; series: Series[]; fmt: (n: number) => string; height?: number; label: string }>(), { height: 170 });
const { show, hide } = useChartTip();
const host = ref<HTMLElement>();
const W = ref(0);
let ro: ResizeObserver | undefined;
onMounted(() => { W.value = host.value!.clientWidth; ro = new ResizeObserver(() => (W.value = host.value!.clientWidth)); ro.observe(host.value!); });
onBeforeUnmount(() => ro?.disconnect());

const m = { l: 40, r: 10, t: 10, b: 22 };
const niceMax = (v: number) => { const p = Math.pow(10, Math.floor(Math.log10(v || 1))); for (const k of [1, 2, 2.5, 5, 10]) if (k * p >= v) return k * p; return 10 * p; };
const max = computed(() => niceMax(Math.max(...props.cols.flatMap((c) => props.series.map((s) => c.vals[s.key] ?? 0)), 1e-9)));
const iw = computed(() => W.value - m.l - m.r), ih = computed(() => props.height - m.t - m.b);
const x = (i: number) => m.l + (props.cols.length < 2 ? iw.value / 2 : (iw.value * i) / (props.cols.length - 1));
const y = (v: number) => m.t + ih.value - (ih.value * v) / max.value;
const every = computed(() => Math.ceil(props.cols.length / (W.value < 520 ? 4 : 9)));
const ticks = computed(() => [0, 1, 2, 3, 4].map((i) => ({ y: y((max.value * i) / 4), text: props.fmt((max.value * i) / 4) })));
const lines = computed(() => props.series.map((s) => ({ ...s, pts: props.cols.map((c, i) => `${x(i)},${y(c.vals[s.key] ?? 0)}`).join(" "), last: { cx: x(props.cols.length - 1), cy: y(props.cols.at(-1)?.vals[s.key] ?? 0) } })));
const cw = computed(() => iw.value / Math.max(1, props.cols.length - 1));
const tipOf = (c: Col) => ({ title: c.title ?? c.label, rows: props.series.map((s) => ({ color: s.color, label: s.name, value: props.fmt(c.vals[s.key] ?? 0) })) });
</script>

<template>
  <div ref="host" class="ch" :style="{ minHeight: height + 'px' }">
    <svg v-if="W" :width="W" :height="height" role="img" :aria-label="label">
      <g v-for="t in ticks" :key="t.y"><line :x1="m.l" :x2="W - m.r" :y1="t.y" :y2="t.y" class="grid" /><text :x="m.l - 6" :y="t.y + 4" text-anchor="end">{{ t.text }}</text></g>
      <text v-for="(c, i) in cols" v-show="i % every === 0" :key="'l' + i" :x="x(i)" :y="height - 6" text-anchor="middle">{{ c.label }}</text>
      <g v-for="l in lines" :key="l.key"><polyline :points="l.pts" fill="none" stroke-width="2" stroke-linejoin="round" :style="{ stroke: l.color }" /><circle :cx="l.last.cx" :cy="l.last.cy" r="4" class="dot" :style="{ fill: l.color }" /></g>
      <rect v-for="(c, i) in cols" :key="'hit' + i" :x="x(i) - cw / 2" :y="m.t" :width="cw" :height="ih" class="hit" @pointermove="show($event, tipOf(c))" @pointerleave="hide" />
    </svg>
  </div>
</template>

<style scoped>
.ch { width: 100%; min-width: 0; }
svg { display: block; overflow: visible; }
text { font: 11px var(--sk-font-mono); fill: var(--sk-ink3); }
.grid { stroke: var(--sk-line); stroke-width: 1; }
.dot { stroke: var(--sk-raised); stroke-width: 2; }
.hit { fill: transparent; } .hit:hover { fill: color-mix(in oklab, var(--sk-ink) 6%, transparent); }
</style>
