<script setup lang="ts">
import type { Tone } from "~/utils/tone";

defineProps<{ name: string; tone: Tone; text: string }>();
</script>

<template>
  <header class="provider__head" data-test="provider-head">
    <slot name="logo" />
    <h2 class="provider__name">{{ name }}</h2>
    <BasePill :tone="tone" data-test="provider-state">{{ text }}</BasePill>
  </header>
</template>
