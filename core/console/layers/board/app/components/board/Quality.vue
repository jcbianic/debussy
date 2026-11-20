<script setup lang="ts">
// A board's quality trend, as its rail's section reads it: for each figure its last value, its gap over the window and a bar per measured
// card, then the five hot spots with what weighs them and their share, and the median time of `debussy test`. The brick computed
// every figure (`boardQualitySeries` and `boardQualityHot` word them). Presenter.
const props = defineProps<{ trend: BoardQuality | null }>();
const { t } = useI18n();
const tongue = useTongue();
const { lasting } = useFormat();
const series = computed(() => (props.trend ? boardQualitySeries(props.trend, tongue.value) : []));
const hot = computed(() => (props.trend ? boardQualityHot(props.trend, tongue.value) : { spots: [], share: "" }));
</script>

<template>
  <p v-if="!trend" class="board-none" data-test="quality-none">{{ t('board.quality.none') }}</p>
  <p v-else-if="!series.length && !hot.spots.length" class="board-none" data-test="quality-none">{{ t('board.quality.empty') }}</p>
  <template v-else>
    <div v-for="s in series" :key="s.key" class="board-quality" data-test="quality-series">
      <p class="board-quality__head"><span>{{ s.label }}</span><b class="num">{{ s.last }}</b><small class="num" :title="t('board.quality.gap', { from: s.from, to: s.to })">{{ s.gap }}</small></p>
      <BaseBars :bars="s.bars" :from="s.from" :to="s.to" :label="s.label" />
    </div>
    <div v-if="hot.spots.length" data-test="quality-hot">
      <p class="board-quality__head"><span>{{ t('board.quality.hot') }}</span><b class="num" data-test="quality-hot-share" :title="t('board.quality.hotShare')">{{ hot.share }}</b></p>
      <ul class="board-agents">
        <li v-for="h in hot.spots" :key="h.path"><span class="board-quality__path">{{ h.path }}</span><small class="num" :title="t('board.quality.hotWeight')">{{ h.weight }}</small></li>
      </ul>
    </div>
    <BaseFacts v-if="trend.time_median_s !== null" :facts="[{ label: t('board.quality.median'), value: lasting(trend.time_median_s) }]" data-test="quality-time" />
  </template>
</template>
