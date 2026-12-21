<script setup lang="ts">
defineProps<{ title?: string; description?: string }>();
</script>

<template>
  <span v-if="title" class="role" :title="description || undefined" data-test="role">{{ title }}</span>
</template>
