<script setup lang="ts">
// A card's state: a word the console shows as it is, without a tint, since the core gives it no meaning. « sans état » when it has none
// yet.
const { t } = useI18n();
defineProps<{ state: string }>();
</script>

<template>
  <BasePill :outline="!state" data-test="card-state">{{ state || t("card.noState") }}</BasePill>
</template>
