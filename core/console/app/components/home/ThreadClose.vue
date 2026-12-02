<script setup lang="ts">
// The row under a conversation's title in the panel that reads it: « Clore : » then the two ways to close it, done or dropped. It decides nothing: it emits the outcome chosen,
// which is why the session layer's panel, that knows no outcome, only gives it a slot (`actions`). `busy` disables both while the layout acts. Presenter: the layout closes.
defineProps<{ busy: boolean }>();
defineEmits<{ close: [outcome: "done" | "dropped"] }>();
const { t } = useI18n();
</script>

<template>
  <div class="closer" role="group" :aria-label="t('shell.home.threads.closing.group')">
    <span class="closer__label">{{ t('shell.home.threads.closing.label') }}</span>
    <span class="closer__pair">
      <button type="button" class="closer__done" :disabled="busy" :title="t('shell.home.threads.closing.doneTitle')" data-act="close-done" @click="$emit('close', 'done')"><UIcon name="i-lucide-check" class="icon-s" />{{ t('shell.home.threads.closing.done') }}</button>
      <button type="button" class="closer__dropped" :disabled="busy" :title="t('shell.home.threads.closing.droppedTitle')" data-act="close-dropped" @click="$emit('close', 'dropped')"><UIcon name="i-lucide-x" class="icon-s" />{{ t('shell.home.threads.closing.dropped') }}</button>
    </span>
  </div>
</template>
