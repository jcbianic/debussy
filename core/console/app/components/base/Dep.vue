<script setup lang="ts">
import type { PlacedCard } from "../../utils/tile";

const ICONS = { director: "i-lucide-hand", working: "i-lucide-activity", blocked: "i-lucide-lock", failed: "i-lucide-circle-x", idle: "i-lucide-pause", arrived: "i-lucide-check" };
const icon = computed(() => (props.tone ? ICONS[props.tone] : props.partial ? "i-lucide-lock" : ""));
</script>

<template>
  <NuxtLink :to="to" class="dep" :data-tone="tone" :data-partial="partial || undefined">
    <UIcon v-if="icon" :name="icon" class="icon-s" /><b>{{ id }}</b>{{ state }}
  </NuxtLink>
</template>
