<script setup lang="ts">
// An identifier: shortened to eight characters, whole in a tooltip (`full` shows it whole).
defineProps<{ id: string; full?: boolean }>();
</script>

<template>
  <span class="mono short-id" :title="id">{{ full ? id : shortId(id) }}</span>
</template>
