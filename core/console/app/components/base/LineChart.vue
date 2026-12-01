<script setup lang="ts">
// A history drawn as lines, from `min` (0) to `max` (100 unless said otherwise, with the gridlines `grid`), over the whole span from `start` to `end`, so a silence at either end stays empty. A series
// is a line in pieces never joined to one another (where nothing was read, where it started again); a lone point is a dot. Its hue
// comes from the brick's CSS, through `data-series`; its legend says what it is, then `unit`. `label` names the chart for a screen reader.
// A `band` (low, high) is laid under the lines. A point may carry an `id` (it is then a dot one focuses, whose Enter or click emits `pick(id)`), a `label` (what hovering it says)
// and `hollow` (an empty dot, off the line: it is not of the same kind as the others). A value beyond [min, max] rests at the edge, marked when its point has an id (ADR 0104 D1, card 261).
type Point = { t: number; v: number; id?: number | string; label?: string; hollow?: boolean };
const props = defineProps<{
  start: string;
  end: string;
  series: readonly { key: string; label: string; pieces: readonly (readonly Point[])[] }[];
  unit: string;
  label: string;
  min?: number;
  max?: number;
  grid?: readonly number[];
  band?: { low: number; high: number } | null;
}>();
const emit = defineEmits<{ pick: [id: number | string] }>();

const bottom = computed(() => props.min ?? 0);
const top = computed(() => props.max ?? 100);
const gridlines = computed(() => props.grid ?? [0, 25, 50, 75, 100]);
const { dayTime } = useFormat();
const W = 600, H = 160, PAD = 6;
const from = computed(() => Date.parse(props.start));
const span = computed(() => Math.max(1, Date.parse(props.end) - from.value));
const x = (t: number) => PAD + ((t - from.value) / span.value) * (W - 2 * PAD);
const reach = computed(() => Math.max(1e-9, top.value - bottom.value));
const y = (v: number) => PAD + (H - 2 * PAD) * (1 - (Math.min(top.value, Math.max(bottom.value, v)) - bottom.value) / reach.value);
const beyond = (v: number) => v < bottom.value || v > top.value;
const bar = computed(() => {
  if (!props.band) return null;
  const hi = y(props.band.high);
  return { y: hi, height: Math.max(1.5, y(props.band.low) - hi) };
});
const lines = computed(() => props.series.map((s) => ({
  key: s.key,
  pieces: s.pieces.map((piece) => {
    const placed = piece.map((p) => ({ x: x(p.t).toFixed(1), y: y(p.v).toFixed(1), id: p.id, label: p.label, hollow: p.hollow === true, edge: beyond(p.v) }));
    return { line: placed.filter((p) => !p.hollow), dots: placed.filter((p) => p.id !== undefined || p.hollow) };
  }),
})));
</script>

<template>
  <div class="line-chart">
    <svg class="line-chart__plot" :viewBox="`0 0 ${W} ${H}`" preserveAspectRatio="none" role="img" :aria-label="label">
      <line v-for="g in gridlines" :key="g" class="line-chart__grid" :x1="PAD" :x2="W - PAD" :y1="y(g)" :y2="y(g)" />
      <rect v-if="bar" class="line-chart__band" :x="PAD" :width="W - 2 * PAD" :y="bar.y" :height="bar.height" />
      <g v-for="l in lines" :key="l.key" :data-series="l.key">
        <template v-for="(piece, i) in l.pieces" :key="i">
          <polyline v-if="piece.line.length > 1" class="line-chart__line" :points="piece.line.map((p) => `${p.x},${p.y}`).join(' ')" />
          <circle v-else-if="piece.line[0] && !piece.dots.length" class="line-chart__dot" :cx="piece.line[0].x" :cy="piece.line[0].y" r="2.5" />
          <template v-for="(p, j) in piece.dots" :key="j">
            <circle v-if="p.edge && p.id !== undefined" class="line-chart__edge" :cx="p.x" :cy="p.y" r="6" />
            <circle
              class="line-chart__point" :class="{ 'line-chart__point--hollow': p.hollow }" :cx="p.x" :cy="p.y" r="3.5"
              :tabindex="p.id !== undefined ? 0 : undefined" :role="p.id !== undefined ? 'button' : undefined" :aria-label="p.label"
              @click="p.id !== undefined && emit('pick', p.id)" @keydown.enter="p.id !== undefined && emit('pick', p.id)"
            ><title v-if="p.label">{{ p.label }}</title></circle>
          </template>
        </template>
      </g>
    </svg>
    <div class="line-chart__axis"><span>{{ dayTime(start) }}</span><span>{{ dayTime(end) }}</span></div>
    <ul class="line-chart__legend">
      <li v-for="s in series" :key="s.key" :data-series="s.key">{{ s.label }}</li>
      <li v-if="unit">{{ unit }}</li>
    </ul>
  </div>
</template>
