<script setup lang="ts">
import type { CardDetail } from "~/data/types";

// Le montage de l'onglet : l'orchestrateur lit et agit, le présentateur affiche (voir composables/useTestsOrchestrator).
const props = defineProps<{ detail: CardDetail }>();
const o = useTestsOrchestrator(() => props.detail);
</script>

<template>
  <CardTestsView :vm="o.vm.value" :real="o.real.value" @rerun="o.rerun" />
</template>
