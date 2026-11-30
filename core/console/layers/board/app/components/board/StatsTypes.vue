<script setup lang="ts">
// « Par type » of a board's stats (ADR 0078): a block per type, its median cost and lead stacked, each beside its target, a median over it marked (a table would
// cut at the rail's width). Drawn alike in the rail's fold and on the stats page; nothing when no type has a target. Presenter.
import type { BoardStats } from "../../utils/boardStats";

const props = defineProps<{ types: BoardStats["by_type"] }>();
const { t } = useI18n();
const tongue = useTongue();
const rows = computed(() => boardTargetRows(props.types, tongue.value));
</script>

<template>
  <ul v-if="rows.length" class="board-types" data-test="board-stats-types">
    <li v-for="row in rows" :key="row.type">
      <b>{{ row.label }}</b>
      <span class="board-types__row"><small>{{ t('board.stats.typeCost') }}</small><span :data-miss="row.cost.miss ? '' : undefined" :title="row.cost.title || undefined" class="num">{{ row.cost.text }}</span></span>
      <span class="board-types__row"><small>{{ t('board.stats.typeLead') }}</small><span :data-miss="row.lead.miss ? '' : undefined" :title="row.lead.title || undefined" class="num">{{ row.lead.text }}</span></span>
    </li>
  </ul>
</template>
