<script setup lang="ts">
// The head of a lot's page, whole (ADR 0104 D3, card 598): given a board and a lot name (ids alone, as the route hands it back), it finds the lot in the board's own read
// (`useBoardLots`, the key the strip and the configuration read: one read, so a gesture shows in the strip too), and acts: land, abandon, reopen, change the goal.
const props = defineProps<{ board: string; lot: string; clock: () => number }>();
const l = useBoardLots(() => props.board);
const found = computed(() => boardLotNamed(l.lots.value, props.lot));
// The count that leads to the panel on a narrow screen: the same read as the panel's (its key is the lot as the board spells it).
const talk = useBoardLotTalk(() => props.board, () => found.value?.name ?? props.lot);
</script>

<template>
  <BoardLotHead :board="board" :name="lot" :lot="found" :meaning="l.meaning.value" :clock="clock" :talks="talk.tally.value" :busy="l.acting.busy.value" :failure="l.acting.failure.value" @land="l.land" @abandon="l.abandon" @reopen="l.reopen" @goal="(name: string, goal: string) => l.setGoal(name, goal)" />
</template>
