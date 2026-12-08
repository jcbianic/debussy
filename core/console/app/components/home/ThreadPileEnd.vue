<script setup lang="ts">
// The end of the pile, in the panel's body once the last thread is closed (or stepped past): « Plus rien dans cette liste » when no thread is left, « Fin de la liste » when some were left behind and may be seen
// again, then the tally of the way (done, dropped, replied) and the way back to the Home. It decides nothing: it emits `back` (the last thread left) and `home`. Presenter: the layout holds the pile.
defineProps<{ left: number; tally: { done: number; dropped: number; replied: readonly string[] } }>();
defineEmits<{ back: []; home: [] }>();
const { t } = useI18n();
</script>

<template>
  <section class="pile-end" data-test="pile-end">
    <UIcon name="i-lucide-check-check" class="pile-end__icon" />
    <h3 class="pile-end__title" data-test="pile-end-title">{{ left ? t('shell.home.threads.pile.end.rest') : t('shell.home.threads.pile.end.empty') }}</h3>
    <dl class="tally" data-test="pile-tally">
      <div><dt>{{ t('shell.home.threads.pile.end.done') }}</dt><dd class="num">{{ tally.done }}</dd></div>
      <div><dt>{{ t('shell.home.threads.pile.end.dropped') }}</dt><dd class="num">{{ tally.dropped }}</dd></div>
      <div><dt>{{ t('shell.home.threads.pile.end.replied') }}</dt><dd class="num">{{ tally.replied.length }}</dd></div>
    </dl>
    <div class="pile-end__acts">
      <UButton v-if="left" color="neutral" variant="outline" size="sm" icon="i-lucide-chevron-up" :label="t('shell.home.threads.pile.end.back', { n: left }, left)" data-act="pile-back" @click="$emit('back')" />
      <UButton color="primary" size="sm" icon="i-lucide-house" :label="t('shell.home.threads.pile.end.home')" data-act="pile-home" @click="$emit('home')" />
    </div>
  </section>
</template>
