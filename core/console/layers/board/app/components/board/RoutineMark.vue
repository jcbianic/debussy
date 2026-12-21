<script setup lang="ts">
defineProps<{ label: string; to: string }>();
const { t } = useI18n();
</script>

<template>
  <NuxtLink :to="to" class="cardtile__mark" :title="t('board.routines.mark', { label })" :aria-label="t('board.routines.mark', { label })" data-test="card-routine-mark">
    <UIcon name="i-lucide-repeat" class="icon-s" />
  </NuxtLink>
</template>
