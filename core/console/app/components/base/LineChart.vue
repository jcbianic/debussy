<script setup lang="ts">
// `isolable`: a click on a series of the legend leaves it alone in the chart, a second one brings the others back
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
  tick?: (v: number) => string;
  isolable?: boolean;
}>();
const emit = defineEmits<{ pick: [id: number | string] }>();

const bottom = computed(() => props.min ?? 0);
const top = computed(() => props.max ?? 100);
const gridlines = computed(() => props.grid ?? [0, 25, 50, 75, 100]);
const { dayTime } = useFormat();
const tongue = useTongue();
// three labels, the bottom, the middle and the top; with no scale given the chart is of shares, and its top says so
const share = computed(() => props.min === undefined && props.max === undefined);
const ticks = computed(() => [top.value, (top.value + bottom.value) / 2, bottom.value].map((v, i) => (props.tick ? props.tick(v) : `${decimal(v, tongue.value)}${share.value && i < 2 ? " %" : ""}`)));
const chosen = ref("");
const alone = computed(() => (props.series.some((s) => s.key === chosen.value) ? chosen.value : ""));
const isolate = (key: string) => { chosen.value = alone.value === key ? "" : key; };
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
const lines = computed(() => props.series.filter((s) => !alone.value || s.key === alone.value).map((s) => ({
  key: s.key,
  pieces: s.pieces.map((piece) => {
    const placed = piece.map((p) => ({ x: x(p.t).toFixed(1), y: y(p.v).toFixed(1), id: p.id, label: p.label, hollow: p.hollow === true, edge: beyond(p.v) }));
    return { line: placed.filter((p) => !p.hollow), dots: placed.filter((p) => p.id !== undefined || p.hollow) };
  }),
})));
</script>

<template>
  <div class="line-chart">
    <div class="line-chart__frame">
      <div class="line-chart__ticks num" aria-hidden="true" data-test="chart-ticks"><span v-for="(v, i) in ticks" :key="i">{{ v }}</span></div>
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
    </div>
    <div class="line-chart__axis"><span>{{ dayTime(start) }}</span><span>{{ dayTime(end) }}</span></div>
    <ul class="line-chart__legend">
      <li v-for="s in series" :key="s.key" :data-series="s.key" :data-off="(alone && alone !== s.key) || undefined">
        <button v-if="isolable && series.length > 1" type="button" class="line-chart__pick" :aria-pressed="alone === s.key" :title="alone === s.key ? $t('shell.chart.all') : $t('shell.chart.alone', { label: s.label })" @click="isolate(s.key)">{{ s.label }}</button>
        <template v-else>{{ s.label }}</template>
      </li>
      <li v-if="unit">{{ unit }}</li>
    </ul>
  </div>
</template>
