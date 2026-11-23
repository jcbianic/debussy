<script setup lang="ts">
// An agent's role (its short title) on one truncated line, its description in the tooltip; nothing when the role is empty.
// A presenter shared by every surface that shows an agent.
defineProps<{ title?: string; description?: string }>();
</script>

<template>
  <span v-if="title" class="role" :title="description || undefined" data-test="role">{{ title }}</span>
</template>
