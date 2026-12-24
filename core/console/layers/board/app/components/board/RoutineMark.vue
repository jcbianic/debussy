<script setup lang="ts">
// `issue` set (not 0 nor empty): the routine's card armed this one with it (card 670); 0 or absent: a card the routine opened itself.
defineProps<{ label: string; to: string; issue?: string | number }>();
const { t } = useI18n();
</script>

<template>
  <NuxtLink :to="to" class="cardtile__mark" :data-armed="issue ? '' : undefined" :title="issue ? t('board.routines.armedMark', { label, issue }) : t('board.routines.mark', { label })" :aria-label="issue ? t('board.routines.armedMark', { label, issue }) : t('board.routines.mark', { label })" data-test="card-routine-mark">
    <UIcon name="i-lucide-repeat" class="icon-s" /><b v-if="issue" class="num">#{{ issue }}</b>
  </NuxtLink>
</template>
