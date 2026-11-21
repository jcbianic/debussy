<script setup lang="ts">
// An id to copy, never to read: an icon on a button that emits `copy` with the id, whole. The id lives only in the clipboard and in the
// tooltip (an id is what a command takes: ADR 0076, the CLI resolves no name). Presenter: the page copies it (`useCopyId`: the clipboard is an effect).
defineProps<{ id: string }>();
defineEmits<{ copy: [id: string] }>();
</script>

<template>
  <button type="button" class="copy-id" :title="`Copier l'identifiant ${id}`" aria-label="Copier l'identifiant" data-test="copy-id" @click.stop="$emit('copy', id)">
    <UIcon name="i-lucide-copy" class="icon-s" />
  </button>
</template>
