<script setup lang="ts">
// A card's journal, oldest first: when, who, what. It only grows.
import type { EntryView } from "../../utils/cards";

defineProps<{ journal: EntryView[] }>();
</script>

<template>
  <ol class="card-journal" data-test="card-journal">
    <li v-for="e in journal" :key="e.id ?? e.at">
      <time class="num" :datetime="e.at">{{ shortTime(e.at) }}</time>
      <span><b>{{ e.actor_name }}</b> {{ cardEntryText(e) }}</span>
    </li>
  </ol>
</template>
