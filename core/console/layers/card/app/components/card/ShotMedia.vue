<script setup lang="ts">
// The media of one side of a capture (card 507): an image, or, when its name says a video, a player. The name picks the player and the domain
// checks at the deposit that the bytes say the same (`cardArtifactIsVideo`). The player keeps its native controls here; it only draws.
defineProps<{ src: string; name: string; alt: string }>();
</script>

<template>
  <video v-if="cardArtifactIsVideo({ name })" :src="src" :aria-label="alt" controls preload="metadata" playsinline data-test="card-shot-video" />
  <img v-else :src="src" :alt="alt">
</template>
