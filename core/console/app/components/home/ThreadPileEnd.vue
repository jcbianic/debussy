<script setup lang="ts">
defineProps<{ left: number; tally: { done: number; dropped: number; replied: readonly string[] } }>();
defineEmits<{ back: []; home: [] }>();
const { t } = useI18n();
</script>

<template>
  <section class="pile-end" data-test="pile-end">
    <UIcon name="i-lucide-check-check" class="pile-end__icon" />
    <h3 class="pile-end__title" data-test="pile-end-title">{{ left ? t('shell.home.threads.pile.end.rest') : t('shell.home.threads.pile.end.empty') }}</h3>
    <BaseFacts class="pile-end__tally" :facts="[
      { label: t('shell.home.threads.pile.end.done'), value: tally.done },
      { label: t('shell.home.threads.pile.end.dropped'), value: tally.dropped },
      { label: t('shell.home.threads.pile.end.replied'), value: tally.replied.length },
    ]" data-test="pile-tally" />
    <div class="pile-end__acts">
      <UButton v-if="left" color="neutral" variant="outline" size="sm" icon="i-lucide-chevron-up" :label="t('shell.home.threads.pile.end.back', { n: left }, left)" data-act="pile-back" @click="$emit('back')" />
      <UButton color="primary" size="sm" icon="i-lucide-house" :label="t('shell.home.threads.pile.end.home')" data-act="pile-home" @click="$emit('home')" />
    </div>
  </section>
</template>
