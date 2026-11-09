<script setup lang="ts">
// The machine's history: a line per measure, in % used from 0 to 100, over the whole period (from `start` to `end`), so a silence at
// either end stays empty. A line stops at a gap (utils/host.ts, `hostSegments`). The period is chosen above it (v-model).
import type { HostHistoryView, HostPeriod } from "../../utils/host";

const props = defineProps<{ history: HostHistoryView }>();
const period = defineModel<HostPeriod>({ required: true });

const W = 600, H = 160, PAD = 6;
const from = computed(() => Date.parse(props.history.start));
const span = computed(() => Math.max(1, Date.parse(props.history.end) - from.value));
const x = (t: number) => PAD + ((t - from.value) / span.value) * (W - 2 * PAD);
const y = (v: number) => PAD + (H - 2 * PAD) * (1 - Math.min(100, Math.max(0, v)) / 100);
const lines = computed(() =>
  HOST_KEYS.map((key) => ({ key, pieces: hostSegments(props.history.points, key).map((s) => s.map((p) => `${x(p.t).toFixed(1)},${y(p.v).toFixed(1)}`)) })),
);
</script>

<template>
  <section class="host-history" data-test="host-history">
    <div class="host-history__bar">
      <h2>Historique</h2>
      <BaseSegmented v-model="period" :options="HOST_PERIODS" label="Période de l'historique" />
    </div>
    <p class="host-history__status" role="status" data-test="host-history-status">{{ hostHistoryStatus(history) }}</p>
    <svg v-if="history.points.length" class="host-chart" :viewBox="`0 0 ${W} ${H}`" preserveAspectRatio="none" role="img"
         aria-label="Historique de la machine : CPU, mémoire, swap et disque, en pourcentage utilisé">
      <line v-for="g in [0, 25, 50, 75, 100]" :key="g" class="host-chart__grid" :x1="PAD" :x2="W - PAD" :y1="y(g)" :y2="y(g)" />
      <g v-for="l in lines" :key="l.key" class="host-chart__series" :data-measure="l.key">
        <template v-for="(piece, i) in l.pieces" :key="i">
          <polyline v-if="piece.length > 1" class="host-chart__line" :points="piece.join(' ')" />
          <circle v-else class="host-chart__dot" :cx="piece[0]!.split(',')[0]" :cy="piece[0]!.split(',')[1]" r="2.5" />
        </template>
      </g>
    </svg>
    <div v-if="history.points.length" class="host-chart__axis"><span>{{ hostWhen(history.start) }}</span><span>{{ hostWhen(history.end) }}</span></div>
    <ul v-if="history.points.length" class="host-chart__legend">
      <li v-for="key in HOST_KEYS" :key="key" :data-measure="key">{{ HOST_LABELS[key] }}</li>
      <li>de 0 à 100 % utilisé</li>
    </ul>
  </section>
</template>
