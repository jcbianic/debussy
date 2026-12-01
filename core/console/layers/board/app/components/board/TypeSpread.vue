<script setup lang="ts">
// One cell of a type's stats (ADR 0078): its median and its range in words, then a track with the band, the median's tick and a point per card. A point
// the brick marks is a diamond, the latest card is ringed, and each opens its card; its title and its words name the card and its value. For a screen
// reader: a sentence (`role="img"`) and the points as a list. The brick said everything: this only draws. Presenter.
import type { BoardTypeCell } from "../../utils/boardStats";

defineProps<{ cell: BoardTypeCell }>();
const { t } = useI18n();
</script>

<template>
  <div class="type-spread" :data-measure="cell.measure" data-test="type-spread">
    <span class="sr-only" role="img" :aria-label="cell.sentence" />
    <div class="type-spread__head"><small>{{ cell.name }}</small><b class="num" data-test="type-median">{{ cell.median ?? '—' }}</b></div>
    <p class="type-spread__range" data-test="type-range">{{ cell.range }}</p>
    <p v-if="cell.empty" class="type-spread__none" data-test="type-none">{{ t('board.stats.typeNone') }}</p>
    <div v-else class="type-spread__track">
      <span v-if="cell.band" class="type-spread__band" :style="{ left: `${cell.band.left}%`, width: `${cell.band.width}%` }" aria-hidden="true" data-test="type-band" />
      <span v-if="cell.median_pct !== null" class="type-spread__median" :style="{ left: `${cell.median_pct}%` }" aria-hidden="true" data-test="type-tick" />
      <ul class="type-spread__points" :aria-label="t('board.stats.pointsList')" data-test="type-points">
        <li v-for="p in cell.points" :key="p.card" :style="{ left: `${p.pct}%` }">
          <NuxtLink :to="cardPath({ id: p.card })" :title="p.title" :data-flag="p.flag ? '' : undefined" :data-recent="p.recent ? '' : undefined" :data-pinned="p.pinned ? '' : undefined"><span class="sr-only">{{ p.reading }}</span></NuxtLink>
        </li>
      </ul>
    </div>
  </div>
</template>
