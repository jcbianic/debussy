<script setup lang="ts">
import type { Card, CardDetail } from "~/data/types";

// Le montage de l'onglet : l'orchestrateur lit et agit, le présentateur affiche (voir composables/usePostmortemOrchestrator).
const props = defineProps<{ card: Card; detail: CardDetail }>();
const o = usePostmortemOrchestrator(() => props.card, () => props.detail);
</script>

<template>
  <CardPostmortemView v-model:draft="o.draft.value" :vm="o.vm.value" @submit="o.submit" @edit="o.edit" @cancel="o.cancel" />
</template>
