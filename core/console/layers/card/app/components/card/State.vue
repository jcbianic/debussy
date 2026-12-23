<script setup lang="ts">
// The state by its board's label, its id in the title, without a tint since the core gives it no meaning; and how long the card has been so, in the same pill.
const { t } = useI18n();
defineProps<{ state: string; label?: string; since?: string }>();
</script>

<template>
  <BasePill :outline="!state" :title="state || undefined" data-test="card-state">{{ label || state || t("card.noState") }}<span v-if="state && since" class="card-state__since num" data-test="card-since"> · {{ since }}</span></BasePill>
</template>
