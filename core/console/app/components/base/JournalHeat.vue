<script setup lang="ts">
// The 24 hours of a UTC day as cells, each darker with more lines against `max` (the busiest hour shown beside it). Decoration: the numbers
// are in the titles and in the rows' volume.
import type { JournalDigestDay } from "~/utils/journal";

defineProps<{ hours: JournalDigestDay["hours"]; max: number }>();
</script>

<template>
  <span class="journal-heat" aria-hidden="true">
    <i v-for="(n, h) in hours" :key="h" :data-level="journalIntensity(n, max) || undefined" :title="`${String(h).padStart(2, '0')} h : ${n} ligne${n > 1 ? 's' : ''}`" />
  </span>
</template>
