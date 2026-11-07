<script setup lang="ts">
import type { CardDetail } from "~/data/types";

// Le montage de l'onglet : l'orchestrateur lit et agit, le présentateur affiche (voir composables/useDiffOrchestrator).
const props = defineProps<{ detail: CardDetail }>();
const o = useDiffOrchestrator(() => props.detail);
</script>

<template>
  <CardDiffView :vm="o.vm.value" @add-comment="o.addComment" @remove-comment="o.removeComment" @send-all="o.sendAll" />
</template>
