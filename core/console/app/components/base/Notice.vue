<script setup lang="ts">
defineProps<{ tone?: "bad" | "warn" | "info"; icon?: string }>();
</script>

<template>
  <p class="notice" :data-tone="tone" :role="tone === 'bad' ? 'alert' : undefined">
    <UIcon v-if="icon" :name="icon" class="icon-m" />
    <slot />
  </p>
</template>
