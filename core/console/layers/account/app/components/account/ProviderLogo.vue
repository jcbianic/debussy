<script setup lang="ts">
// The mark of a provider, drawn at the head of its section (decorative: its name is beside it).
defineProps<{ mark: "claude" | "mistral" }>();
</script>

<template>
  <svg v-if="mark === 'claude'" class="provider__logo" viewBox="0 0 24 24" aria-hidden="true">
    <g fill="#d97757">
      <rect v-for="angle in [0, 45, 90, 135]" :key="angle" x="10.8" y="2" width="2.4" height="20" rx="1.2" :transform="`rotate(${angle} 12 12)`" />
    </g>
  </svg>
  <svg v-else class="provider__logo" viewBox="0 0 24 24" aria-hidden="true">
    <g fill="#fa520f"><rect x="3" y="4" width="4" height="16" /><rect x="17" y="4" width="4" height="16" /><rect x="7" y="8" width="4" height="4" /><rect x="13" y="8" width="4" height="4" /><rect x="10" y="12" width="4" height="4" /></g>
  </svg>
</template>
