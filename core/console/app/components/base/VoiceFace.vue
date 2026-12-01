<script setup lang="ts">
// A voice's face, round: its image, or the initial of its name when it has none (the Director's, as the header and the workflow draw it). The one rule of the initial;
// its size and its ring are its place's (`class`). Presenter.
import type { Voice } from "~/utils/persona";

defineProps<{ voice: Voice }>();
</script>

<template>
  <img v-if="voice.face" :src="voice.face" alt="">
  <span v-else class="voice__initial" aria-hidden="true">{{ voice.name.charAt(0).toUpperCase() }}</span>
</template>
