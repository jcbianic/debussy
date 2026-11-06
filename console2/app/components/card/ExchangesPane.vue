<script setup lang="ts">
import type { Card, CardDetail } from "~/data/types";
import type { ExchangeRow } from "~/utils/exchanges";

// Le montage de l'onglet : l'orchestrateur lit et agit, le présentateur affiche (voir composables/useExchangesOrchestrator).
const props = defineProps<{ card: Card; detail: CardDetail; rows: ExchangeRow[] }>();
const o = useExchangesOrchestrator(() => props.card, () => props.detail, () => props.rows);
</script>

<template>
  <CardExchangesView v-model:reply="o.reply.value" v-model:refusing="o.refusing.value" v-model:refuse-note="o.refuseNote.value" :vm="o.vm.value" @pick="o.pick" @validate="o.validate" @refuse="o.refuse" @send-reply="o.sendReply" />
</template>
