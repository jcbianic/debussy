<script setup lang="ts">
// The action « Converser » with an agent, the same wherever the agent is shown (its badge, its pill, its place in a rail, its page): an
// icon, or with `labelled` the word beside it. It names whom it is for to whoever cannot see (`name`), and asks; the page opens the
// conversation. A presenter.
defineProps<{ name: string; labelled?: boolean }>();
defineEmits<{ talk: [] }>();
</script>

<template>
  <button type="button" class="talk-button" :data-labelled="labelled || undefined" :title="$t('shell.talk.with', { name })" :aria-label="$t('shell.talk.with', { name })" data-test="talk-button" @click.stop.prevent="$emit('talk')">
    <UIcon name="i-lucide-message-square" class="icon-s" />
    <span v-if="labelled">{{ $t('shell.talk.label') }}</span>
  </button>
</template>
