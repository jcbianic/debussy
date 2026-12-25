<script setup lang="ts">
// `issue`, the reference the card keeps (`owner/name#12`), set: the routine's card armed this one with it (card 670); empty, 0 or absent: a card the routine opened itself.
const props = defineProps<{ label: string; to: string; issue?: string | number }>();
const n = computed(() => String(props.issue || "").split("#").at(-1));
const { t } = useI18n();
</script>

<template>
  <NuxtLink :to="to" class="cardtile__mark" :data-armed="n ? '' : undefined" :title="n ? t('board.routines.armedMark', { label, issue: n }) : t('board.routines.mark', { label })" :aria-label="n ? t('board.routines.armedMark', { label, issue: n }) : t('board.routines.mark', { label })" data-test="card-routine-mark">
    <UIcon name="i-lucide-repeat" class="icon-s" /><b v-if="n" class="num">#{{ n }}</b>
  </NuxtLink>
</template>
