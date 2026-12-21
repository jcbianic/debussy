<script setup lang="ts">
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
