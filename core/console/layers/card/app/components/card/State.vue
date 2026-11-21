<script setup lang="ts">
// A card's state: a word the console shows as it is, without a tint, since the core gives it no meaning. « sans état » when it has none
// yet. `since`, how long it has been so, is an attribute of the pill, not its text: the header draws it in the pill (card.css) when it is too narrow for a pill of its own.
const { t } = useI18n();
defineProps<{ state: string; since?: string }>();
</script>

<template>
  <BasePill :outline="!state" :data-since="since" data-test="card-state">{{ state || t("card.noState") }}</BasePill>
</template>
