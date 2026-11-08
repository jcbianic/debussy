<script setup lang="ts">
import type { Card, CardDetail } from "~/data/types";

// Le montage de l'onglet : l'orchestrateur lit et agit, le présentateur affiche (voir composables/useQuestionsOrchestrator).
const props = defineProps<{ card: Card; detail: CardDetail }>();
const o = useQuestionsOrchestrator(() => props.card, () => props.detail);
</script>

<template>
  <CardQuestionsView v-model:free="o.free.value" v-model:ask="o.ask.value" :vm="o.vm.value" :err="o.err.value" @pick="o.pick" @step="o.go" @send-batch="o.sendBatch" @send-free="o.sendFree" @send-ask="o.sendAsk" @drop-draft="o.dropDraft" />
</template>
