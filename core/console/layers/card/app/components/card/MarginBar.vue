<script setup lang="ts">
// The bar of the margin, « Fil k sur N ‹ › » (card 543): where the Formatted view's threads are read from, one at a time. It only shows the thread now current (`current`, 0-based, -1
// before the first) among `count`, and says `step` (±1) when ‹ or › is clicked; what a step does (bring the passage up, pulse it) is the text's. The tooltips read the keys the console
// gives `thread.next` / `thread.prev`, read only.
defineProps<{ current: number; count: number }>();
const emit = defineEmits<{ step: [by: 1 | -1] }>();
const { t } = useI18n();
const keyboard = useKeyboard();   // in setup: a computed read on the server has no instance, and inject gives nothing
const prevKeys = computed(() => commandKbds(keyboard.bound.value, "thread.prev").join(" "));
const nextKeys = computed(() => commandKbds(keyboard.bound.value, "thread.next").join(" "));
const tip = (label: string, keys: string) => (keys ? `${label} (${keys})` : label);
</script>

<template>
  <div class="source__margin-bar" role="group" :aria-label="t('card.source.barLabel')" data-test="margin-bar">
    <span class="source__margin-pos" aria-live="polite" data-test="margin-bar-pos">{{ current < 0 ? t("card.source.barIdle", { n: count }, count) : t("card.source.bar", { k: current + 1, n: count }) }}</span>
    <button type="button" :disabled="current <= 0" :aria-label="t('card.source.barPrev')" :title="tip(t('card.source.barPrev'), prevKeys)" data-test="margin-bar-prev" @click="emit('step', -1)"><UIcon name="i-lucide-chevron-left" /></button>
    <button type="button" :disabled="current >= count - 1" :aria-label="t('card.source.barNext')" :title="tip(t('card.source.barNext'), nextKeys)" data-test="margin-bar-next" @click="emit('step', 1)"><UIcon name="i-lucide-chevron-right" /></button>
  </div>
</template>
