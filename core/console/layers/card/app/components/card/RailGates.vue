<script setup lang="ts">
// The gates ahead of a card (`CardDetail.gates`, judged once by the core): a row each, the state's label and « open » or, held, who holds it
// and what it takes, in the domain's own words. Presenter.
import type { CardDetail } from "../../utils/cards";

defineProps<{ gates: CardDetail["gates"] }>();
const { t } = useI18n();
const WHO = {
  handler: "card.gates.who.handler",
  children: "card.gates.who.children",
  director: "card.gates.who.director",
} as const;
</script>

<template>
  <ul class="rail-gates" data-test="rail-gates">
    <li v-for="g in gates" :key="g.state" :data-held="!g.open || undefined">
      <b>{{ g.label }}</b>
      <span v-if="g.open" class="rail-gates__open">· {{ t("card.gates.open") }}</span>
      <span v-for="(h, i) in g.holds" :key="i" class="rail-gates__hold">· {{ t(WHO[h.who]) }} : {{ h.what }}</span>
    </li>
  </ul>
</template>
