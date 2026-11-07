<script setup lang="ts">
import type { Model } from "~/data/types";
// Modèle par activité : coût par session réussie, taux de réussite, part d'usage. La teinte de la case suit la part d'usage.
// Décision : quel modèle par défaut pour chaque activité ; le levier est dans la ligne.
const { gw, p, levers, setLever } = useControl();
const { show, hide } = useChartTip();
const matrix = computed(() => modelMatrix(p.value.cur));
const counts = computed(() => Object.fromEntries(ACTIVITIES.map((a) => [a, aggregate(p.value.cur.filter((s) => s.activity === a))])) as Record<(typeof ACTIVITIES)[number], ReturnType<typeof aggregate>>);
const modelItems = MODELS.map((m) => ({ value: m, label: MODEL_LABEL[m] }));
</script>

<template>
  <ControlCard title="Modèle par activité" hint="Quel modèle pour quelle activité : le moins cher réussit-il autant ?">
    <p class="leg"><span>Case : <b>coût par session réussie</b>, taux de réussite, part d'usage. La teinte suit la part d'usage.</span></p>
    <div class="tbl" role="table" aria-label="Coût, réussite et usage par modèle et par activité">
      <div class="hd" role="row"><span role="columnheader">Activité</span><span v-for="m in MODELS" :key="m" role="columnheader"><i :style="{ background: `var(--m-${m})` }" />{{ MODEL_LABEL[m] }}</span><span role="columnheader">Modèle par défaut</span></div>
      <div v-for="a in ACTIVITIES" :key="a" class="tr" role="row">
        <span role="cell" class="act"><b>{{ ACTIVITY_LABEL[a] }}</b><small class="num">{{ counts[a].n }} sessions · {{ usd(counts[a].cost, 0) }}</small></span>
        <span v-for="m in MODELS" :key="m" role="cell" class="cell" :style="{ background: `color-mix(in oklab, var(--m-${m}) ${Math.round(matrix[a][m].share * 45)}%, var(--sk-sunk))` }"
          @pointermove="show($event, { title: `${ACTIVITY_LABEL[a]} · ${MODEL_LABEL[m]}`, rows: [{ label: 'Sessions', value: String(matrix[a][m].n) }, { label: 'Part d\'usage', value: pct(matrix[a][m].share) }, { label: 'Réussite', value: matrix[a][m].n ? pct(matrix[a][m].successRate, 1) : '—' }, { label: 'Coût par réussite', value: matrix[a][m].n ? usd(matrix[a][m].costPerSuccess) : '—' }] })" @pointerleave="hide">
          <template v-if="matrix[a][m].n"><b class="num">{{ usd(matrix[a][m].costPerSuccess) }}</b><small class="num">{{ pct(matrix[a][m].successRate) }} OK · {{ pct(matrix[a][m].share) }}</small></template><template v-else><small>—</small></template>
        </span>
        <span v-if="!gw.live.value" role="cell"><USelect :model-value="levers.model[a]" :items="modelItems" value-key="value" size="sm" class="w-28" :aria-label="`Modèle par défaut : ${ACTIVITY_LABEL[a]}`" @update:model-value="setLever({ lever: 'model', activity: a, value: $event as Model })" /></span>
      </div>
    </div>
  </ControlCard>
</template>

<style scoped>
.leg { margin: 0; font-size: 12.5px; color: var(--sk-ink3); } .leg b { color: var(--sk-ink2); }
.tbl { display: flex; flex-direction: column; gap: 4px; }
.hd, .tr { display: grid; grid-template-columns: minmax(120px, 1.1fr) repeat(3, minmax(96px, 1fr)) 124px; align-items: stretch; gap: 6px; font-size: 13px; }
.hd { align-items: center; font: 600 11px var(--sk-font-mono); letter-spacing: .06em; text-transform: uppercase; color: var(--sk-ink3); } .hd i { display: inline-block; width: 9px; height: 9px; border-radius: 2px; margin-right: 6px; }
.tr { align-items: center; } .act { display: flex; flex-direction: column; } .act small { color: var(--sk-ink3); font-size: 12px; }
.cell { display: flex; flex-direction: column; justify-content: center; min-height: 46px; padding: 6px 8px; border-radius: var(--sk-radius); } .cell small { font-size: 11.5px; color: var(--sk-ink2); }
@media (max-width: 760px) { .hd { display: none; } .tr { grid-template-columns: repeat(3, minmax(0, 1fr)); padding: 6px 0; border-bottom: 1px solid var(--sk-line); } .act { grid-column: 1 / -1; flex-direction: row; gap: 8px; align-items: baseline; } .tr > :last-child { grid-column: 1 / -1; } }
</style>
