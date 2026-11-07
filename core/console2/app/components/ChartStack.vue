<script setup lang="ts">
// Barres empilées par colonne (un jour par colonne), en SVG à la main. Lignes de référence optionnelles (capacité, réserve).
// Largeur mesurée (ResizeObserver) : lisible de 400 px à une page large.
type Col = { label: string; title?: string; vals: Record<string, number> };
type Series = { key: string; name: string; color: string; hatch?: boolean };
const props = withDefaults(defineProps<{
  cols: Col[]; series: Series[]; fmt: (n: number) => string; axis?: (n: number) => string; height?: number; yMax?: number;
  lines?: { value: number; label: string }[]; label: string;
}>(), { height: 220 });
const { show, hide } = useChartTip();
const host = ref<HTMLElement>();
const W = ref(0);
let ro: ResizeObserver | undefined;
onMounted(() => { W.value = host.value!.clientWidth; ro = new ResizeObserver(() => (W.value = host.value!.clientWidth)); ro.observe(host.value!); });
onBeforeUnmount(() => ro?.disconnect());
const uid = useId();

const m = { l: 40, r: 6, t: 8, b: 22 };
const total = (c: Col) => props.series.reduce((a, s) => a + (c.vals[s.key] ?? 0), 0);
const niceMax = (v: number) => { const p = Math.pow(10, Math.floor(Math.log10(v || 1))); for (const k of [1, 2, 2.5, 5, 10]) if (k * p >= v) return k * p; return 10 * p; };
const max = computed(() => props.yMax ?? niceMax(Math.max(...props.cols.map(total), ...(props.lines ?? []).map((l) => l.value), 1e-9)));
const iw = computed(() => W.value - m.l - m.r), ih = computed(() => props.height - m.t - m.b);
const bw = computed(() => iw.value / Math.max(1, props.cols.length));
const barW = computed(() => Math.max(2, Math.min(26, bw.value * 0.7)));
const every = computed(() => Math.ceil(props.cols.length / (W.value < 520 ? 4 : 9)));
const y = (v: number) => m.t + ih.value - (ih.value * v) / max.value;
const ticks = computed(() => [0, 1, 2, 3, 4].map((i) => ({ y: y((max.value * i) / 4), text: (props.axis ?? props.fmt)((max.value * i) / 4) })));
// Segments : une pile par colonne, du bas vers le haut, dans l'ordre des séries.
const bars = computed(() => props.cols.map((c, i) => {
  let top = m.t + ih.value;
  const x = m.l + bw.value * i + (bw.value - barW.value) / 2;
  const segs = props.series.flatMap((s) => {
    const v = c.vals[s.key] ?? 0, h = (ih.value * v) / max.value;
    if (h <= 0) return [];
    top -= h;
    return [{ key: s.key, x, y: top, h, fill: s.hatch ? `url(#h-${uid})` : s.color }];
  });
  return { i, x, segs, label: c.label };
}));
const tipOf = (c: Col) => ({ title: c.title ?? c.label, rows: [...props.series.filter((s) => (c.vals[s.key] ?? 0) > 0).map((s) => ({ color: s.hatch ? "var(--sk-line2)" : s.color, label: s.name, value: props.fmt(c.vals[s.key]!) })), { label: "Total", value: props.fmt(total(c)) }] });
</script>

<template>
  <div ref="host" class="ch" :style="{ minHeight: height + 'px' }">
    <svg v-if="W" :width="W" :height="height" role="img" :aria-label="label">
      <defs><pattern :id="`h-${uid}`" width="5" height="5" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="5" height="5" class="hb" /><line x1="0" y1="0" x2="0" y2="5" class="hl" /></pattern></defs>
      <g v-for="t in ticks" :key="t.y"><line :x1="m.l" :x2="W - m.r" :y1="t.y" :y2="t.y" class="grid" /><text :x="m.l - 6" :y="t.y + 4" text-anchor="end">{{ t.text }}</text></g>
      <g v-for="b in bars" :key="b.i">
        <rect v-for="s in b.segs" :key="s.key" :x="b.x" :y="s.y" :width="barW" :height="s.h" rx="1.5" :style="{ fill: s.fill }" class="seg" />
        <text v-if="b.i % every === 0" :x="m.l + bw * b.i + bw / 2" :y="height - 6" text-anchor="middle">{{ b.label }}</text>
      </g>
      <g v-for="l in lines" :key="l.label"><line :x1="m.l" :x2="W - m.r" :y1="y(l.value)" :y2="y(l.value)" class="ref" /><text :x="W - m.r - 2" :y="y(l.value) - 4" text-anchor="end" class="reft">{{ l.label }}</text></g>
      <rect v-for="(c, i) in cols" :key="'hit' + i" :x="m.l + bw * i" :y="m.t" :width="bw" :height="ih" class="hit" @pointermove="show($event, tipOf(c))" @pointerleave="hide" />
    </svg>
  </div>
</template>

<style scoped>
.ch { width: 100%; min-width: 0; }
svg { display: block; overflow: visible; }
text { font: 11px var(--sk-font-mono); fill: var(--sk-ink3); }
.grid { stroke: var(--sk-line); stroke-width: 1; }
.seg { stroke: var(--sk-raised); stroke-width: 1; }
.hb { fill: var(--sk-sunk); } .hl { stroke: var(--sk-line2); stroke-width: 1.5; }
.ref { stroke: var(--sk-ink2); stroke-width: 1.5; stroke-dasharray: 4 3; }
.reft { fill: var(--sk-ink2); font-weight: 600; paint-order: stroke; stroke: var(--sk-raised); stroke-width: 3px; }
.hit { fill: transparent; } .hit:hover { fill: color-mix(in oklab, var(--sk-ink) 6%, transparent); }
</style>
