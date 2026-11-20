<script setup lang="ts">
// An id to copy: the id in monospace, on a button that emits `copy` with it, whole. An id is what a command takes, and it comes from here
// (ADR 0076: the CLI resolves no name). Presenter: the page copies it (`useCopyId`: the clipboard is an effect).
defineProps<{ id: string }>();
defineEmits<{ copy: [id: string] }>();
</script>

<template>
  <button type="button" class="copy-id mono" :title="`Copier l'identifiant ${id}`" :aria-label="`Copier l'identifiant ${id}`" data-test="copy-id" @click.stop="$emit('copy', id)">
    {{ id }}<UIcon name="i-lucide-copy" class="icon-s copy-id__icon" />
  </button>
</template>
