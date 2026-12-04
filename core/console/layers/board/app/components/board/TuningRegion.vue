<script setup lang="ts">
// The tuning of a card in the form that creates it, whole (ADR 0104 D3, ADR 0115): it takes the board and the type, reads the defaults of the
// agent that takes the card (`useBoardTuning`, once) and holds the draft; what it gives back, in `v-model:tuning`, is what the Director chose,
// the one thing it cannot send itself.
import type { TuningRequest } from "../../utils/cardTuning.ts";

const props = defineProps<{ board: string; type: string }>();
const tuning = defineModel<TuningRequest | undefined>("tuning", { default: undefined });
const t = useBoardTuning(() => props.board, () => props.type);
watch(t.request, (asked) => { tuning.value = asked; });
watch(tuning, (now) => { if (!now && t.request.value) t.reset(); });   // the card was posted: the form is empty again
</script>

<template>
  <BoardTuning v-if="t.shown.value && t.tuned.value" :shown="t.shown.value" :harnesses="t.tuned.value.harnesses" :unheld="t.unheld.value" @pick="(field, value) => (field === 'harness' ? t.pickHarness(value) : t.pickValue(field, value))" />
</template>
