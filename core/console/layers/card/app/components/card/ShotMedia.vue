<script setup lang="ts">
// The name picks the player and the domain checks at the deposit that the bytes say the same (`cardArtifactIsVideo`). A player has no native controls: it gives its element to the bar of the proof (`player`).
defineProps<{ src: string; name: string; alt: string }>();
const emit = defineEmits<{ player: [el: HTMLVideoElement | null]; toggle: [] }>();
</script>

<template>
  <video v-if="cardArtifactIsVideo({ name })" :ref="(el) => emit('player', el as HTMLVideoElement | null)" :src="src" :aria-label="alt" preload="metadata" playsinline data-test="card-shot-video" @click="emit('toggle')" />
  <img v-else :src="src" :alt="alt">
</template>
