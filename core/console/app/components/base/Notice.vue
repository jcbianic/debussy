<script setup lang="ts">
// A boxed message. `bad` makes it an alert announced by screen readers; `warn` is tinted, not announced.
defineProps<{ tone?: "bad" | "warn" | "info"; icon?: string }>();
</script>

<template>
  <p class="notice" :data-tone="tone" :role="tone === 'bad' ? 'alert' : undefined">
    <UIcon v-if="icon" :name="icon" class="icon-m" />
    <slot />
  </p>
</template>
