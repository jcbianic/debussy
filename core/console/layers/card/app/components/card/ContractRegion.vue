<script setup lang="ts">
// Region (ADR 0104 D3): reads through useCardContract (the page's own read of the card, no request more); a card with no contract says so, once it is read.
const { t } = useI18n();
const props = defineProps<{ card: string }>();
const { contract, read } = useCardContract(toRef(props, "card"));
</script>

<template>
  <CardContract v-if="contract" :contract="contract" :card="card" />
  <BaseEmpty v-else-if="read" data-test="card-no-contract">{{ t("card.contract.none") }}</BaseEmpty>
</template>
