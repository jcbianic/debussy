<script setup lang="ts">
// Tabs that are pages: a link each, the current one marked by the router (`aria-current`). `label` names them for screen readers.
defineProps<{ tabs: readonly { to: string; label: string }[]; label: string }>();
</script>

<template>
  <nav class="tabs" :aria-label="label">
    <NuxtLink v-for="t in tabs" :key="t.to" :to="t.to" class="tabs__tab" :data-test="`tab-${t.label}`">{{ t.label }}</NuxtLink>
  </nav>
</template>
