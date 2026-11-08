<script setup lang="ts">
import type { CardDetail } from "~/data/types";

// Le montage de l'onglet : l'orchestrateur lit et agit, le présentateur affiche (voir composables/useProofsOrchestrator).
const props = defineProps<{ detail: CardDetail }>();
const o = useProofsOrchestrator(() => props.detail);
</script>

<template>
  <CardProofImagesView :vm="o.vm.value" @review="o.review" @regen="o.regen" @add-draft="o.addDraft" @remove-draft="o.removeDraft" @send-all="o.sendAll" @clear-error="o.clearError" />
</template>
