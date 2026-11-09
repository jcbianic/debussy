<script setup lang="ts">
// A rounded label; the tint comes from the theme (`data-tone`), not from the component.
defineProps<{ tone?: Tone; outline?: boolean }>();
</script>

<template>
  <span class="pill" :data-tone="tone" :data-outline="outline || undefined"><slot /></span>
</template>
