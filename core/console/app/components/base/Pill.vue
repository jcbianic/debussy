<script setup lang="ts">
defineProps<{ tone?: Tone; outline?: boolean }>();
</script>

<template>
  <span class="pill" :data-tone="tone" :data-outline="outline || undefined"><slot /></span>
</template>
