<script setup lang="ts">
// A history drawn as lines, from 0 to `max` (100 unless said otherwise, with the gridlines `grid`), over the whole span from `start` to `end`, so a silence at either end stays empty. A series
// is a line in pieces never joined to one another (where nothing was read, where it started again); a lone point is a dot. Its hue
// comes from the brick's CSS, through `data-series`; its legend says what it is, then `unit`. `label` names the chart for a screen reader.
const props = defineProps<{
  start: string;
  end: string;
  series: readonly { key: string; label: string; pieces: readonly (readonly { t: number; v: number }[])[] }[];
  unit: string;
  label: string;
  max?: number;
  grid?: readonly number[];
}>();

const top = computed(() => props.max ?? 100);
const gridlines = computed(() => props.grid ?? [0, 25, 50, 75, 100]);
const { dayTime } = useFormat();
const W = 600, H = 160, PAD = 6;
const from = computed(() => Date.parse(props.start));
const span = computed(() => Math.max(1, Date.parse(props.end) - from.value));
const x = (t: number) => PAD + ((t - from.value) / span.value) * (W - 2 * PAD);
const y = (v: number) => PAD + (H - 2 * PAD) * (1 - Math.min(top.value, Math.max(0, v)) / top.value);
const lines = computed(() => props.series.map((s) => ({ key: s.key, pieces: s.pieces.map((piece) => piece.map((p) => ({ x: x(p.t).toFixed(1), y: y(p.v).toFixed(1) }))) })));
</script>

<template>
  <div class="line-chart">
    <svg class="line-chart__plot" :viewBox="`0 0 ${W} ${H}`" preserveAspectRatio="none" role="img" :aria-label="label">
      <line v-for="g in gridlines" :key="g" class="line-chart__grid" :x1="PAD" :x2="W - PAD" :y1="y(g)" :y2="y(g)" />
      <g v-for="l in lines" :key="l.key" :data-series="l.key">
        <template v-for="(piece, i) in l.pieces" :key="i">
          <polyline v-if="piece.length > 1" class="line-chart__line" :points="piece.map((p) => `${p.x},${p.y}`).join(' ')" />
          <circle v-else-if="piece[0]" class="line-chart__dot" :cx="piece[0].x" :cy="piece[0].y" r="2.5" />
        </template>
      </g>
    </svg>
    <div class="line-chart__axis"><span>{{ dayTime(start) }}</span><span>{{ dayTime(end) }}</span></div>
    <ul class="line-chart__legend">
      <li v-for="s in series" :key="s.key" :data-series="s.key">{{ s.label }}</li>
      <li>{{ unit }}</li>
    </ul>
  </div>
</template>
