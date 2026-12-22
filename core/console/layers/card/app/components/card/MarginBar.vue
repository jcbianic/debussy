<script setup lang="ts">
// It only shows the counts, the thread now current (`current`, 0-based, -1 before the first) among `count`, and says `step` (±1); what a step does is the text's.
defineProps<{ current: number; count: number; waiting?: number; tally?: { total: number; open: number } }>();
const emit = defineEmits<{ step: [by: 1 | -1] }>();
const { t } = useI18n();
const keyboard = useKeyboard();   // read in setup: a computed read on the server has no instance, and inject gives nothing
const prevKeys = computed(() => commandKbds(keyboard.bound.value, "thread.prev").join(" "));
const nextKeys = computed(() => commandKbds(keyboard.bound.value, "thread.next").join(" "));
const tip = (label: string, keys: string) => (keys ? `${label} (${keys})` : label);
</script>

<template>
  <div class="source__margin-bar" role="group" :aria-label="t('card.source.barLabel')" data-test="margin-bar">
    <span v-if="tally?.total" class="source__margin-count" :title="t('card.source.tally', { total: tally.total, open: tally.open }, tally.total)" data-test="source-tally">
      <UIcon name="i-lucide-gavel" class="source__margin-ico" aria-hidden="true" /><b class="source__margin-n num" aria-hidden="true">{{ tally.open }}</b><span class="source__margin-word">{{ t("card.source.toSettle", { n: tally.open }) }}</span>
    </span>
    <span v-if="waiting" class="source__margin-count card-thread__pending" :title="t('card.source.waiting', { n: waiting }, waiting)" data-test="source-waiting">
      <UIcon name="i-lucide-clock" class="source__margin-ico" aria-hidden="true" /><b class="source__margin-n num" aria-hidden="true">{{ waiting }}</b><span class="source__margin-word">{{ t("card.source.waiting", { n: waiting }, waiting) }}</span>
    </span>
    <template v-if="count">
      <span class="source__margin-pos" aria-live="polite" data-test="margin-bar-pos">{{ current < 0 ? t("card.source.barCount", { n: count }, count) : t("card.source.bar", { k: current + 1, n: count }) }}</span>
      <button type="button" :disabled="current <= 0" :aria-label="t('card.source.barPrev')" :title="tip(t('card.source.barPrev'), prevKeys)" data-test="margin-bar-prev" @click="emit('step', -1)"><UIcon name="i-lucide-chevron-left" /></button>
      <button type="button" :disabled="current >= count - 1" :aria-label="t('card.source.barNext')" :title="tip(t('card.source.barNext'), nextKeys)" data-test="margin-bar-next" @click="emit('step', 1)"><UIcon name="i-lucide-chevron-right" /></button>
    </template>
  </div>
</template>
