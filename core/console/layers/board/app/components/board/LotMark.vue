<script setup lang="ts">
// The pip of the lot that carries a card (card 568), for the `mark` slot of its tile: the lot's name, drawn apart once the lot has landed.
defineProps<{ lot: string; landed?: boolean }>();
const { t } = useI18n();
</script>

<template>
  <span class="lotpip" :data-landed="landed || undefined" :title="landed ? t('board.lots.pipLanded', { name: lot }) : t('board.lots.pip', { name: lot })" data-test="card-lot-mark">
    <UIcon name="i-lucide-package" class="icon-s" />{{ lot }}
  </span>
</template>
