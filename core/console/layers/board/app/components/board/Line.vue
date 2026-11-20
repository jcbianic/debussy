<script setup lang="ts">
// What waits on a board, whatever the reason, grouped by reason (its board is full, its start is to come, its state is full or paused,
// a gate holds it), each card a link to its card with its place in line and since when. The brick listed and ordered them; this draws them.
// Presenter: it takes the cards, it draws them.
import type { BoardWaiting } from "../../utils/boards";
const { shortTime } = useFormat();
const { t } = useI18n();
const tongue = useTongue();

const props = defineProps<{ board: string; cards: BoardWaiting[] }>();
const groups = computed(() => boardWaitingGroups(props.cards, tongue.value));
</script>

<template>
  <div v-if="groups.length" class="board-line" data-test="board-line">
    <section v-for="g in groups" :key="g.reason" class="board-line__group" :data-reason="g.reason">
      <h4 class="board-line__title">{{ g.label }}</h4>
      <ul class="board-line__cards">
        <li v-for="w in g.cards" :key="w.card">
          <span v-if="w.rank" class="num">{{ t('board.line.rank', { rank: w.rank }) }}</span>
          <NuxtLink :to="boardCardPath(board, w.card)" class="board-link">{{ w.title }}</NuxtLink>
          <small v-if="w.since">{{ t('board.line.since', { time: shortTime(w.since) }) }}</small>
        </li>
      </ul>
    </section>
  </div>
  <p v-else class="board-none" data-test="board-line-none">{{ t('board.line.none') }}</p>
</template>
