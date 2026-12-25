<script setup lang="ts">
// Where a request goes: a card of the instance's own board, and where it was asked from.
defineProps<{ target: string; fromName: string }>();
const { t } = useI18n();
</script>

<template>
  <p class="ask-evolution__to" data-test="ask-evolution-to">
    <UIcon name="i-lucide-sprout" class="icon-s" /><b>{{ t('shell.evolution.card') }}</b><UIcon name="i-lucide-arrow-right" class="icon-s" /><span>{{ target }}</span>
    <span class="ask-evolution__from"><UIcon name="i-lucide-corner-down-right" class="icon-s" />{{ fromName }}</span>
  </p>
</template>
