<script setup lang="ts">
// The content of a Structure cell once the measure has had its say (card 311): the state in words, then what the plan promised that was found and what is missing, as the view says.
// A cell the plan has not judged yet (no measure) says « promis », as the other proofs do. It computes nothing.
import type { CardContract } from "../../utils/cards";

type Cell = CardContract["rows"][number]["cells"][number];
const props = defineProps<{ cell: Cell }>();
const { t } = useI18n();
const word = computed(() => {
  const { state, why } = props.cell;
  if (state === "unmeasured" && why) return t("card.contract.unmeasuredWhy", { why: why === "tool" ? t("card.contract.whyTool") : t("card.contract.whyConsole") });
  if (state === "verified") return t("card.contract.verified");
  if (state === "unproven") return t("card.contract.unproven");
  if (state === "unmeasured") return t("card.contract.unmeasured");
  return t("card.contract.promised");
});
</script>

<template>
  <UIcon name="i-lucide-blocks" class="icon-s" /> <span data-test="card-contract-state">{{ word }}</span>
  <ul v-if="cell.found.length || cell.missing.length" class="card-contract__detail">
    <li v-if="cell.found.length" data-test="card-contract-found">{{ t("card.contract.found") }} : {{ cell.found.join(", ") }}</li>
    <li v-if="cell.missing.length" data-test="card-contract-missing">{{ t("card.contract.missing") }} : {{ cell.missing.join(", ") }}</li>
  </ul>
</template>
