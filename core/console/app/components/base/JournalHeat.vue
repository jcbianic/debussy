<script setup lang="ts">
import type { JournalDigestDay } from "~/utils/journal";

defineProps<{ hours: JournalDigestDay["hours"]; max: number }>();
</script>

<template>
  <span class="journal-heat" aria-hidden="true">
    <i v-for="(n, h) in hours" :key="h" :data-level="journalIntensity(n, max) || undefined" :title="`${String(h).padStart(2, '0')} h : ${n} ligne${n > 1 ? 's' : ''}`" />
  </span>
</template>
