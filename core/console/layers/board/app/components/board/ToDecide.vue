<script setup lang="ts">
// The board's header says what waits for the Director on it: « 2 à trancher · 1 réponse » (a part at zero is left out, the whole pill when both
// are), and opens the verdict panel on the card that has waited longest (the one that awaits a verdict since the longest) when there is one.
const props = defineProps<{ verdicts: number; answers: number; first?: { id: number; board: string; title: string } }>();
const emit = defineEmits<{ open: [card: number] }>();
const { t } = useI18n();
const text = computed(() => [
  props.verdicts ? t("board.toDecide.verdicts", { n: props.verdicts }) : "",
  props.answers ? t("board.toDecide.answers", { n: props.answers }) : "",
].filter(Boolean).join(" · "));
</script>

<template>
  <template v-if="text">
    <button v-if="first" type="button" class="board-to-decide" :title="first.title" data-test="board-to-decide" @click="emit('open', first.id)"><BasePill tone="warn">{{ text }}</BasePill></button>
    <BasePill v-else tone="warn" class="board-to-decide" data-test="board-to-decide">{{ text }}</BasePill>
  </template>
</template>
