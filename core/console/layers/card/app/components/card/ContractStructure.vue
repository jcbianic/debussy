<script setup lang="ts">
// The content of a Structure cell once the measure has had its say (card 311): the state in words, then what the plan promised that was found and what is missing, as the view says.
// A cell the plan has not judged yet (no measure) says « promis », as the other proofs do. It computes nothing.
import type { CardContract } from "../../utils/cards";

type Cell = CardContract["rows"][number]["cells"][number];
const props = defineProps<{ cell: Cell }>();
const { t } = useI18n();
const word = computed(() => (props.cell.state === "unmeasured" && props.cell.why ? t("card.contract.unmeasuredWhy", { why: props.cell.why }) : t(`card.contract.${props.cell.state}`)));
</script>

<template>
  <UIcon name="i-lucide-blocks" class="icon-s" /> <span data-test="card-contract-state">{{ word }}</span>
  <ul v-if="cell.found.length || cell.missing.length" class="card-contract__detail">
    <li v-if="cell.found.length" data-test="card-contract-found">{{ t("card.contract.found") }} : {{ cell.found.join(", ") }}</li>
    <li v-if="cell.missing.length" data-test="card-contract-missing">{{ t("card.contract.missing") }} : {{ cell.missing.join(", ") }}</li>
  </ul>
</template>
