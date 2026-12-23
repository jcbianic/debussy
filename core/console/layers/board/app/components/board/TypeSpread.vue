<script setup lang="ts">
import type { BoardTypeCell } from "../../utils/boardStats";

defineProps<{ cell: BoardTypeCell; targetsTo: string }>();
const { t } = useI18n();
</script>

<template>
  <div class="type-spread" :data-measure="cell.measure" data-test="type-spread">
    <span class="sr-only" role="img" :aria-label="cell.sentence" />
    <div class="type-spread__head"><small>{{ cell.name }}</small><b class="num" data-test="type-median">{{ cell.median ?? '—' }}</b></div>
    <p class="type-spread__range" data-test="type-range">{{ cell.range }}<template v-if="cell.untracked">{{ " " }}<NuxtLink :to="targetsTo" class="board-link" data-test="type-targets">{{ t('board.stats.targets') }}</NuxtLink></template></p>
    <p v-if="cell.empty" class="type-spread__none" data-test="type-none">{{ t('board.stats.typeNone') }}</p>
    <div v-else class="type-spread__track">
      <span v-if="cell.band" class="type-spread__band" :style="{ left: `${cell.band.left}%`, width: `${cell.band.width}%` }" aria-hidden="true" data-test="type-band" />
      <span v-if="cell.median_pct !== null" class="type-spread__median" :style="{ left: `${cell.median_pct}%` }" aria-hidden="true" data-test="type-tick" />
      <ul class="type-spread__points" :aria-label="t('board.stats.pointsList')" data-test="type-points">
        <li v-for="p in cell.points" :key="p.card" :style="{ left: `${p.pct}%` }">
          <NuxtLink :to="cardPath({ id: p.card })" :title="p.title" :data-flag="p.flag ? '' : undefined" :data-recent="p.recent ? '' : undefined"><span class="sr-only">{{ p.reading }}</span></NuxtLink>
        </li>
      </ul>
    </div>
    <p v-if="cell.bounds" class="type-spread__bounds num" data-test="type-bounds"><span>{{ cell.bounds.min }}</span><span>{{ cell.bounds.max }}</span></p>
  </div>
</template>
