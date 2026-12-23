<script setup lang="ts">
// The console shows the state by its board's label (its id in the title), without a tint, since the core gives it no meaning. `since` is an attribute of the pill, not its text: the header draws it in the pill (card.css) when it is too narrow for a pill of its own.
const { t } = useI18n();
defineProps<{ state: string; label?: string; since?: string }>();
</script>

<template>
  <BasePill :outline="!state" :title="label && label !== state ? state : undefined" :data-since="since" data-test="card-state">{{ label || state || t("card.noState") }}</BasePill>
</template>
