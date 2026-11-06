<script setup lang="ts">
import type { Card, CardDetail } from "~/data/types";

// Le montage de l'onglet : l'orchestrateur lit et agit, le présentateur affiche (voir composables/usePistesOrchestrator).
const props = defineProps<{ card: Card; detail: CardDetail }>();
const o = usePistesOrchestrator(() => props.card, () => props.detail);
</script>

<template>
  <CardPistesView :vm="o.vm.value" :err="o.err.value" @choose="o.choose" @add-comment="o.addComment" @remove-comment="o.removeComment" @send-all="o.sendAll" />
</template>
