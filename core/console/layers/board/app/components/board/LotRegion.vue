<script setup lang="ts">
// The head of a lot's page, whole (ADR 0104 D3, card 598): given a board and a lot name (ids alone, as the route hands it back), it finds the lot in the board's own read
// (`useBoardLots`, the key the strip and the configuration read: one read, so a gesture shows in the strip too), and acts: land, abandon, reopen, change the goal, rename (card 665). A rename tells the page the name being taken (`moving`), so that it finds its lot while the
// address still holds the old one; then it goes to the new address.
const props = defineProps<{ board: string; lot: string; clock: () => number }>();
const emit = defineEmits<{ moving: [name: string] }>();
const l = useBoardLots(() => props.board);
const found = computed(() => boardLotNamed(l.lots.value, props.lot));
// The count that leads to the panel on a narrow screen: the same read as the panel's (its key is the lot as the board spells it).
const talk = useBoardLotTalk(() => props.board, () => found.value?.name ?? props.lot);
const post = computed(() => (talk.loaded.value ? !!talk.steward.value : undefined));
const rename = async (name: string, to: string) => {
  emit("moving", to);
  // The page may show another lot by now: it is left where it is.
  await l.rename(name, to, () => props.lot === name || props.lot === to);
  emit("moving", "");
};
const dismiss = () => { l.acting.failure.value = ""; };
// The page stays from a lot to another: the refusal of the former does not follow, even one still awaited.
let left = false;
watch(() => props.lot, () => { left = l.acting.busy.value; dismiss(); });
watch(() => l.acting.busy.value, (busy) => { if (!busy && left) { left = false; dismiss(); } });
</script>

<template>
  <BoardLotHead :board="board" :name="lot" :lot="found" :lots="l.lots.value" :post="post" :meaning="l.meaning.value" :clock="clock" :talks="talk.tally.value" :busy="l.acting.busy.value" :failure="l.acting.failure.value" @land="l.land" @abandon="l.abandon" @reopen="l.reopen" @rename="rename" @dismiss="dismiss" @goal="(name: string, goal: string) => l.setGoal(name, goal)" />
</template>
