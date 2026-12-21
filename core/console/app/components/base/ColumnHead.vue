<script setup lang="ts">
// The head of a board's column (card 597): its label, the time it takes to empty (slot `drain`, given the `column`, only when its board asks for it), what holds its
// cards back (slot `limit`, given the `state`: in the head of a column of one state) and its count, which is « voir les N » (`stateTo`, the page of the end state's
// cards) when its only state is an end state. Written once for BaseColumns, which draws it inside the column, or, by lanes (`lanes`, card 597), once above all of them:
// a column of several states then carries a line each (its label, its limit, its « voir les N » when it ends), since the cells under it have no head of their own.
import type { CardColumn } from "../../utils/tile";

const props = defineProps<{ column: CardColumn; stateTo?: (state: string) => string; lanes?: boolean }>();
const one = computed(() => (props.column.states.length === 1 ? props.column.states[0]! : undefined));
</script>

<template>
  <header class="columns__head">
    <b :title="column.label">{{ column.label }}</b>
    <span class="columns__head-end"><slot v-if="column.drain" name="drain" :column="column" /><slot v-if="one" name="limit" :state="one.state" /><NuxtLink v-if="stateTo && one && one.end && one.total > 0" :to="stateTo(one.state)" class="columns__see-all" :data-test="`board-state-all-${one.state}`">{{ $t('shell.columns.seeAll', { n: one.total }) }}</NuxtLink><span v-else class="num">{{ column.count }}</span></span>
    <ul v-if="lanes && !one" class="columns__head-states">
      <li v-for="s in column.states" :key="s.state" :data-test="`board-head-state-${s.state}`">
        <span>{{ s.label }}</span>
        <slot name="limit" :state="s.state" />
        <NuxtLink v-if="s.end && s.total > 0 && stateTo" :to="stateTo(s.state)" class="columns__see-all" :data-test="`board-state-all-${s.state}`">{{ $t('shell.columns.seeAll', { n: s.total }) }}</NuxtLink>
        <span v-else-if="s.end && s.total > 0" class="num">{{ s.total }}</span>
      </li>
    </ul>
  </header>
</template>
