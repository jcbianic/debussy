<script setup lang="ts">
// A board's quality trend, as its rail's section reads it: first the figures the board tracks, then for each series (a level of the repository, a tracked figure) its last value, its gap
// over the window and a line with a point per measured card, the usual range laid as a band, and a table that says the same to a screen reader; then the five hot spots with what weighs
// them and their share, and the median time of `debussy test`. The brick computed every figure and the scale is `boardQualityCharts`'s: this draws, and judges nothing. A point asks
// for its card (`pick`). Presenter.
const props = defineProps<{ trend: BoardQuality | null }>();
const emit = defineEmits<{ pick: [card: number | string] }>();
const { t } = useI18n();
const tongue = useTongue();
const { lasting } = useFormat();
const series = computed(() => (props.trend ? boardQualityCharts(props.trend, tongue.value) : []));
const usual = computed(() => (props.trend ? boardQualityUsual(props.trend, tongue.value) : []));
const hot = computed(() => (props.trend ? boardQualityHot(props.trend, tongue.value) : { spots: [], share: "" }));
</script>

<template>
  <p v-if="!trend" class="board-none" data-test="quality-none">{{ t('board.quality.none') }}</p>
  <template v-else>
    <div v-if="usual.length" data-test="quality-usual">
      <p class="board-quality__head"><span>{{ t('board.usual.title') }}</span></p>
      <ul class="board-agents">
        <li v-for="u in usual" :key="u.key + u.side + u.targets"><span>{{ u.label }}</span><small class="num">{{ u.side }}<template v-if="u.targets"> · {{ u.targets }}</template></small></li>
      </ul>
    </div>
    <p v-if="!series.length && !hot.spots.length" class="board-none" data-test="quality-none">{{ t('board.quality.empty') }}</p>
    <div v-for="s in series" :key="s.key" class="board-quality" data-test="quality-series">
      <p class="board-quality__head"><span>{{ s.label }}</span><b class="num">{{ s.last }}</b><small class="num" :title="t('board.quality.gap', { from: s.start, to: s.end })">{{ s.gap }}</small></p>
      <p v-if="s.suite || s.range || s.note" class="board-quality__note"><span v-if="s.suite">{{ s.suite }}</span><span v-if="s.range">{{ s.range }}</span><span v-if="s.note">{{ s.note }}</span></p>
      <BaseLineChart :start="s.start" :end="s.end" :series="s.series" :unit="s.unit" :label="s.label" :min="s.min" :max="s.max" :grid="s.grid" :band="s.band" @pick="emit('pick', $event)" />
    </div>
    <div v-if="series.length" class="sr-only" data-test="quality-table">
      <table v-for="s in series" :key="s.key">
        <caption>{{ t('board.quality.table', { label: s.label }) }}</caption>
        <thead><tr><th>{{ t('board.quality.tableCard') }}</th><th>{{ t('board.quality.tableValue') }}</th><th>{{ t('board.quality.tableStatus') }}</th></tr></thead>
        <tbody><tr v-for="r in s.rows" :key="r.card"><td>{{ r.card }}</td><td>{{ r.value }}</td><td>{{ r.status }}</td></tr></tbody>
      </table>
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
