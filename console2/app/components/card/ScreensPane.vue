<script setup lang="ts">
import type { CardDetail } from "~/data/types";

// Le montage de l'onglet : sur un cœur, les captures réelles (ProofImages) ; en démo, les fils de fer simulés (l'orchestrateur lit et agit, le présentateur affiche).
const props = defineProps<{ detail: CardDetail }>();
const o = useScreensOrchestrator(() => props.detail);
</script>

<template>
  <CardProofImages v-if="o.mode.value.screensFromProofs" :detail="detail" />
  <CardScreensView v-else :vm="o.vm.value" @regen="o.regen" @review="o.review" @add-note="o.addNote" @remove-note="o.removeNote" @send-all="o.sendAll" />
</template>
