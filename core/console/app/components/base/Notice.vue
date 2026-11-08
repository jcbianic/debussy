<script setup lang="ts">
// Un message encadré. `bad` en fait une alerte annoncée par les lecteurs d'écran.
defineProps<{ tone?: "bad" | "info"; icon?: string }>();
</script>

<template>
  <p class="notice" :data-tone="tone" :role="tone === 'bad' ? 'alert' : undefined">
    <UIcon v-if="icon" :name="icon" class="icon-m" />
    <slot />
  </p>
</template>
