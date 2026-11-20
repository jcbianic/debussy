<script setup lang="ts">
// A board's quality trend, as its rail's section reads it: for each figure its last value, its gap over the window and a bar per measured
// card, then the five hot spots with what weighs them and their share, and the median time of `debussy test`. The brick computed
// every figure (`boardQualitySeries` and `boardQualityHot` word them). Presenter.
const props = defineProps<{ trend: BoardQuality | null }>();
const series = computed(() => (props.trend ? boardQualitySeries(props.trend) : []));
const hot = computed(() => (props.trend ? boardQualityHot(props.trend) : { spots: [], share: "" }));
</script>

<template>
  <p v-if="!trend" class="board-none" data-test="quality-none">Qualité pas encore lue.</p>
  <p v-else-if="!series.length && !hot.spots.length" class="board-none" data-test="quality-none">Aucune carte mesurée pour l'instant.</p>
  <template v-else>
    <div v-for="s in series" :key="s.key" class="board-quality" data-test="quality-series">
      <p class="board-quality__head"><span>{{ s.label }}</span><b class="num">{{ s.last }}</b><small class="num" :title="`Écart de ${s.from} à ${s.to}`">{{ s.gap }}</small></p>
      <BaseBars :bars="s.bars" :from="s.from" :to="s.to" :label="s.label" />
    </div>
    <div v-if="hot.spots.length" data-test="quality-hot">
      <p class="board-quality__head"><span>Points chauds</span><b class="num" data-test="quality-hot-share" title="Part du poids de tous les fichiers de la fenêtre">{{ hot.share }}</b></p>
      <ul class="board-agents">
        <li v-for="h in hot.spots" :key="h.path"><span class="board-quality__path">{{ h.path }}</span><small class="num" title="cartes × lignes">{{ h.weight }}</small></li>
      </ul>
    </div>
    <BaseFacts v-if="trend.time_median_s !== null" :facts="[{ label: 'debussy test (médiane 7 j)', value: lasting(trend.time_median_s) }]" data-test="quality-time" />
  </template>
</template>
