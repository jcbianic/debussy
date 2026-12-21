<script setup lang="ts">
defineProps<{ name: string; labelled?: boolean }>();
defineEmits<{ talk: [] }>();
</script>

<template>
  <button type="button" class="talk-button" :data-labelled="labelled || undefined" :title="$t('shell.talk.with', { name })" :aria-label="$t('shell.talk.with', { name })" data-test="talk-button" @click.stop.prevent="$emit('talk')">
    <UIcon name="i-lucide-message-square" class="icon-s" />
    <span v-if="labelled">{{ $t('shell.talk.label') }}</span>
  </button>
</template>
