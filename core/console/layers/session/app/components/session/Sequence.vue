<script setup lang="ts">
// A tree's sequence: a lifeline per session, time going down, a message is an arrow, a run a bar. A click on an arrow
// chooses its pair and its message; the other pairs' arrows fade.
import type { Layout } from "../../utils/sessionTree";

const { t } = useI18n();
defineProps<{ layout: Layout; pair: number | null; item: string | null }>();
const emit = defineEmits<{ select: [pair: number, item: string]; enter: [session: string] }>();
</script>

<template>
  <div class="seq" data-test="sequence">
    <svg class="seq__svg" :width="layout.width" :height="layout.height" :viewBox="`0 0 ${layout.width} ${layout.height}`" role="img" :aria-label="t('session.sequence.label')">
      <defs>
        <marker id="seq-arrow" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="7" markerHeight="7" orient="auto"><path class="seq__head" d="M0 0L8 4L0 8z" /></marker>
        <marker id="seq-result" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="7" markerHeight="7" orient="auto"><path class="seq__head" d="M0 4L4 0L8 4L4 8z" /></marker>
      </defs>
      <g v-for="c in layout.columns" :key="c.id" :data-hue="c.hue" :data-test="`column`" :data-enterable="c.hue !== 'director' || undefined"
         :data-session="c.id" @click="c.hue !== 'director' && emit('enter', c.id)">
        <line class="seq__life" :x1="c.x" :x2="c.x" y1="70" :y2="layout.height" />
        <rect class="seq__head-box" :x="c.x - layout.colWidth / 2 + 8" y="6" :width="layout.colWidth - 16" height="64" rx="3" />
        <text class="seq__name" :x="c.x" y="24" text-anchor="middle">{{ c.name }}<title>{{ c.full }}</title></text>
        <text class="seq__role" :x="c.x" y="37" text-anchor="middle">{{ c.hue === "director" ? t('session.sequence.human') : c.role }}</text>
        <text class="seq__sub" :x="c.x" y="49" text-anchor="middle">{{ c.head }}<title>{{ c.title }}</title></text>
        <text v-if="c.cost" class="seq__cost" :x="c.x" y="61" text-anchor="middle">{{ c.cost }}</text>
      </g>
      <g v-for="(b, i) in layout.bars" :key="`bar-${i}`" :data-hue="layout.columns.find((c) => c.id === b.session)?.hue">
        <rect class="seq__bar" :data-open="b.open || undefined" :x="b.x - 6" :y="b.y1" width="12" :height="Math.max(6, b.y2 - b.y1)" rx="2" />
        <text class="seq__sub" :x="b.labelX" :y="b.y1 + 9" text-anchor="end">{{ b.label }}</text>
      </g>
      <g v-for="a in layout.arrows" :key="a.id" class="seq__hit" :data-hue="a.hue" :data-dim="(pair !== null && a.pair !== pair) || undefined"
         :data-selected="a.id === item || undefined" :data-test="`arrow`" :data-id="a.id" @click="emit('select', a.pair, a.id)">
        <text class="seq__time" x="6" :y="a.y + 3">{{ a.time }}</text>
        <rect class="seq__pad" :x="Math.min(a.x1, a.x2)" :y="a.y - 22" :width="Math.abs(a.x2 - a.x1)" height="34" />
        <text class="seq__label" :x="Math.min(a.x1, a.x2) + 4" :y="a.y - 6">{{ a.label }}</text>
        <path class="seq__arrow" :data-kind="a.kind" :data-side="a.side || undefined" :d="`M${a.x1} ${a.y}H${a.x2}`"
              :marker-end="`url(#${a.kind === 'result' ? 'seq-result' : 'seq-arrow'})`" />
        <text v-if="a.sub" class="seq__sub" :x="Math.min(a.x1, a.x2) + 4" :y="a.y + 12">{{ a.sub }}</text>
      </g>
    </svg>
  </div>
</template>
