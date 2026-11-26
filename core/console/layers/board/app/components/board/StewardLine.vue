<script setup lang="ts">
// The queue of a steward: the cards at work, those to tell (with their due time) and those handled with their outcome (the guard's alone: a stage steward's are under its reliefs); a row leads to its card.
// A keeper chosen shows only its own, said once with a way to let it go. Presenter: the page filters through the brick's view.
import type { BoardQueueRow } from "../../utils/boardStewards";

const props = defineProps<{ board: string; queue: { current: BoardQueueRow[]; upcoming: BoardQueueRow[]; handled: BoardQueueRow[] }; keeper: string; held: boolean; kind: "task" | "stage" }>();
defineEmits<{ unfilter: [] }>();
const { t } = useI18n();
const groups = computed(() => [
  { id: 'current', title: t('board.queue.current'), rows: props.queue.current, none: props.keeper ? t('board.queue.currentNoneKeeper') : t('board.queue.currentNone') },
  { id: 'upcoming', title: props.held ? t('board.queue.upcomingHeld') : t('board.queue.upcoming'), rows: props.queue.upcoming, none: props.keeper ? t('board.queue.upcomingNoneKeeper') : t('board.queue.upcomingNone') },
  ...(props.kind === "task" ? [{ id: 'handled', title: t('board.queue.handled'), rows: props.queue.handled, none: t('board.queue.handledNone') }] : []),
]);
</script>

<template>
  <section class="steward-line" data-test="steward-line">
    <p class="steward-section"><span class="steward-label">{{ t('board.queue.title') }}</span>
      <span v-if="keeper" class="steward-filter" data-test="steward-filter">{{ keeper }}<button type="button" :aria-label="t('board.queue.showAll')" data-test="steward-unfilter" @click="$emit('unfilter')"><UIcon name="i-lucide-x" class="icon-s" /></button></span>
    </p>
    <template v-for="g in groups" :key="g.id">
      <p class="steward-group"><span class="steward-label">{{ g.title }}</span><span class="num">{{ g.rows.length }}</span></p>
      <ul class="steward-rows" :data-test="`steward-${g.id}`">
        <li v-for="r in g.rows" :key="`${r.card}-${r.label}`">
          <NuxtLink :to="cardPath({ id: r.card })" class="steward-row">
            <span class="steward-row__n num">{{ t('board.stewards.cardNo', { n: r.card }) }}</span>
            <span class="steward-row__text"><span>{{ r.title }}</span><small v-if="r.sub">{{ r.sub }}</small></span>
            <BasePill :tone="r.tone" :outline="r.outline">{{ r.label }}</BasePill>
          </NuxtLink>
        </li>
        <li v-if="!g.rows.length" class="steward-none">{{ g.none }}</li>
      </ul>
    </template>
    <p v-if="kind === 'stage'" class="steward-none" data-test="steward-handled-note">{{ t('board.queue.handledElsewhere') }}</p>
  </section>
</template>
