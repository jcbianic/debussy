<script setup lang="ts">
defineProps<{ id: string; full?: boolean }>();
</script>

<template>
  <span class="mono short-id" :title="id">{{ full ? id : shortId(id) }}</span>
</template>
