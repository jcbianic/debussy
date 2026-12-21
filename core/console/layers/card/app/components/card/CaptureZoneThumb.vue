<script setup lang="ts">
// Crops the capture's own file around the zone in CSS (no new file): the frame's custom properties (`cardZoneFrame`) size and centre the image. Presenter.
import type { CardZone } from "../../utils/cards";
const props = defineProps<{ src: string; zone: CardZone; label: string }>();
const emit = defineEmits<{ open: [] }>();
const frame = computed(() => cardZoneFrame(props.zone));
</script>

<template>
  <button type="button" class="zone-thumb" :style="frame" :aria-label="label" :title="label" data-test="zone-thumb" @click="emit('open')">
    <span class="zone-thumb__img"><img :src="src" alt="" draggable="false"><span class="zone-thumb__zone" :data-point="(zone.w === 0 && zone.h === 0) || undefined" data-test="zone-thumb-outline" /></span>
  </button>
</template>
