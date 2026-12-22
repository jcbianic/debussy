<script setup lang="ts">
import type { CardDetail } from "../../utils/cards";

defineProps<{ gates: CardDetail["gates"] }>();
const { t } = useI18n();
const who = computed(() => ({ handler: t("card.gates.who.handler"), children: t("card.gates.who.children"), blockers: t("card.gates.who.blockers"), director: t("card.gates.who.director") }));
</script>

<template>
  <ul class="rail-gates" data-test="rail-gates">
    <li v-for="g in gates" :key="g.state" :data-held="!g.open || undefined">
      <b>{{ g.label }}</b>
      <span v-if="g.open" class="rail-gates__open">{{ t("card.gates.open") }}</span>
      <span v-for="(h, i) in g.holds" :key="i" class="rail-gates__hold">{{ who[h.who] }} : {{ h.what }}</span>
    </li>
  </ul>
</template>
