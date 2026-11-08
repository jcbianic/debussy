<script setup lang="ts">
import type { Card, CardDetail } from "~/data/types";

// Le montage de l'onglet : l'orchestrateur lit et agit, le présentateur affiche (voir composables/useOrchestrationOrchestrator).
const props = defineProps<{ card: Card; detail: CardDetail }>();
const o = useOrchestrationOrchestrator(() => props.card, () => props.detail);
</script>

<template>
  <CardOrchestrationView v-model:text="o.text.value" :vm="o.vm.value" @submit="o.submit" @ask-point="o.askPoint" @open-dock="o.openDock" />
</template>
