<script setup lang="ts">
// What a board has cost and delivered, as facts: the cost by window, the mean per finished card, the median delivery and the failure
// rate over 30 days, the cards by outcome. The brick computed them (`boardStatsFacts` words them). When the board sets targets (ADR 0077), under them
// « Par type »: a block per type, its median cost and lead stacked, each beside its target, a median over it marked (a table would cut at the rail's width). Presenter.
import type { BoardStats } from "../../utils/boards";

const props = defineProps<{ stats: BoardStats | null }>();
const facts = computed(() => (props.stats ? boardStatsFacts(props.stats) : []));
const types = computed(() => boardTargetRows(props.stats?.by_type ?? []));
</script>

<template>
  <template v-if="stats">
    <BaseFacts :facts="facts" data-test="board-stats" />
    <ul v-if="types.length" class="board-types" data-test="board-stats-types">
      <li v-for="t in types" :key="t.type">
        <b>{{ t.label }}</b>
        <span class="board-types__row"><small>Coût</small><span :data-miss="t.cost.miss ? '' : undefined" :title="t.cost.title || undefined" class="num">{{ t.cost.text }}</span></span>
        <span class="board-types__row"><small>Délai</small><span :data-miss="t.lead.miss ? '' : undefined" :title="t.lead.title || undefined" class="num">{{ t.lead.text }}</span></span>
      </li>
    </ul>
  </template>
  <p v-else class="board-none" data-test="board-stats-none">Chiffres pas encore lus.</p>
</template>
