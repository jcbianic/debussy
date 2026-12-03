<script setup lang="ts">
// The content of a cell once a proof has had its say (cards 309, 311): the state in words, then what the view lists: the tests that ran and the commit they ran at, or what the plan promised that was
// found and what is missing. A cell not judged yet says « promis ». It computes nothing.
import type { CardContract } from "../../utils/cards";

type Cell = CardContract["rows"][number]["cells"][number];
const props = defineProps<{ cell: Cell; card: string; commit?: string }>();
const ICONS = { test: "i-lucide-flask-conical", capture: "i-lucide-camera", structure: "i-lucide-blocks" } as const;
const WHY = { tool: tk("card.contract.whyTool"), console: tk("card.contract.whyConsole"), fast: tk("card.contract.whyFast") } as const;
const { t } = useI18n();
const tongue = useTongue();
const word = computed(() => {
  const { state, why } = props.cell;
  if (state === "unmeasured" && why) return t("card.contract.unmeasuredWhy", { why: tongue.value.label(WHY[why]) });
  if (state === "to_see") return t("card.contract.toSee");
  if (state === "verified") return t("card.contract.verified");
  if (state === "unproven") return t("card.contract.unproven");
  if (state === "unmeasured") return t("card.contract.unmeasured");
  return t("card.contract.promised");
});
</script>

<template>
  <UIcon :name="ICONS[cell.proof]" class="icon-s" /> <span data-test="card-contract-state">{{ word }}</span>
  <ul v-if="cell.shots.length || cell.tests.length || cell.found.length || cell.missing.length" class="card-contract__detail">
    <li v-for="s in cell.shots" :key="`${s.type}-${s.version}-${s.key}-${s.config}`"><NuxtLink :to="cardShotPath(Number(card), s)" data-test="card-contract-shot">{{ s.label || s.key }}</NuxtLink></li>
    <li v-if="cell.tests.length" data-test="card-contract-tests">{{ cell.tests.join(", ") }}<template v-if="commit"> · {{ t("card.contract.at", { commit }) }}</template></li>
    <li v-if="cell.found.length" data-test="card-contract-found">{{ t("card.contract.found") }} : {{ cell.found.join(", ") }}</li>
    <li v-if="cell.missing.length" data-test="card-contract-missing">{{ t("card.contract.missing") }} : {{ cell.missing.join(", ") }}</li>
  </ul>
</template>
