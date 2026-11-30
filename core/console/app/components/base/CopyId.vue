<script setup lang="ts">
// An id to copy, never to read (unless a page asks for it `shown`, beside the icon): an icon on a button that emits `copy` with the id, whole. The id lives only in the clipboard and in the
// tooltip (an id is what a command takes: ADR 0076, the CLI resolves no name). Presenter: the page copies it (`useCopyId`: the clipboard is an effect).
defineProps<{ id: string; shown?: boolean }>();
defineEmits<{ copy: [id: string] }>();
const { t } = useI18n();
</script>

<template>
  <button type="button" class="copy-id" :title="t('shell.copyId.title', { id })" :aria-label="t('shell.copyId.label')" data-test="copy-id" @click.stop="$emit('copy', id)">
    <span v-if="shown" class="copy-id__id mono">{{ id }}</span><UIcon name="i-lucide-copy" class="icon-s" />
  </button>
</template>
