<script setup lang="ts">
// The mark ↻ of a card born of a routine (card 470), for the `mark` slot of a card's tile: its label in the tooltip, a link to the board's Routines section (`to`, named by the page).
defineProps<{ label: string; to: string }>();
const { t } = useI18n();
</script>

<template>
  <NuxtLink :to="to" class="cardtile__mark" :title="t('board.routines.mark', { label })" :aria-label="t('board.routines.mark', { label })" data-test="card-routine-mark">
    <UIcon name="i-lucide-repeat" class="icon-s" />
  </NuxtLink>
</template>
