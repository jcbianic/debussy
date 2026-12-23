<script setup lang="ts">
// On a row (`about`: the conversation's title) the two buttons are marks alone, each naming it; elsewhere they are written out.
defineProps<{ busy: boolean; about?: string; of?: string }>();   // `of`: the title the written buttons name
defineEmits<{ close: [outcome: "done" | "dropped"] }>();
const { t } = useI18n();
</script>

<template>
  <span v-if="about !== undefined" class="thread__close" role="group" :aria-label="t('shell.home.threads.closing.about', { title: about })">
    <button type="button" :disabled="busy" :title="t('shell.home.threads.closing.done')" :aria-label="t('shell.home.threads.closing.doneAbout', { title: about })" data-act="close-done" @click="$emit('close', 'done')"><UIcon name="i-lucide-check" class="icon-s" /></button>
    <button type="button" :disabled="busy" :title="t('shell.home.threads.closing.dropped')" :aria-label="t('shell.home.threads.closing.droppedAbout', { title: about })" data-act="close-dropped" @click="$emit('close', 'dropped')"><UIcon name="i-lucide-x" class="icon-s" /></button>
  </span>
  <div v-else class="closer" role="group" :aria-label="t('shell.home.threads.closing.group')">
    <span class="closer__label">{{ t('shell.home.threads.closing.label') }}</span>
    <span class="closer__pair">
      <button type="button" class="closer__done" :disabled="busy" :title="t('shell.home.threads.closing.doneTitle')" :aria-label="of && t('shell.home.threads.closing.doneAbout', { title: of })" data-act="close-done" @click="$emit('close', 'done')"><UIcon name="i-lucide-check" class="icon-s" />{{ t('shell.home.threads.closing.done') }}</button>
      <button type="button" class="closer__dropped" :disabled="busy" :title="t('shell.home.threads.closing.droppedTitle')" :aria-label="of && t('shell.home.threads.closing.droppedAbout', { title: of })" data-act="close-dropped" @click="$emit('close', 'dropped')"><UIcon name="i-lucide-x" class="icon-s" />{{ t('shell.home.threads.closing.dropped') }}</button>
    </span>
  </div>
</template>
