<script setup lang="ts">
// ‹ Artefact n sur N ›: the place of the open piece among the deposited ones, and the way to the one before and after.
defineProps<{ at: number | null; count: number; prev: string | null; next: string | null }>();
const emit = defineEmits<{ tab: [tab: string] }>();
const { t } = useI18n();
</script>

<template>
  <div class="card-artifact-bar__pos num" role="group" :aria-label="t('card.bar.position')">
    <button type="button" :disabled="!prev" :aria-label="t('card.bar.prev')" :title="`${t('card.bar.prev')} [`" data-test="card-bar-prev" @click="prev && emit('tab', prev)"><UIcon name="i-lucide-chevron-left" /></button>
    <span data-test="card-bar-pos">{{ at ? t("card.bar.at", { at, n: count }) : t("card.bar.count", { n: count }, count) }}</span>
    <button type="button" :disabled="!next" :aria-label="t('card.bar.next')" :title="`${t('card.bar.next')} ]`" data-test="card-bar-next" @click="next && emit('tab', next)"><UIcon name="i-lucide-chevron-right" /></button>
  </div>
</template>
