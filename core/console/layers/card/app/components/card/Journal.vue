<script setup lang="ts">
// Le journal d'une carte, du plus ancien au plus récent : quand, qui, quoi. Il ne fait que s'allonger.
import type { EntryView } from "../../utils/cards";

defineProps<{ journal: EntryView[] }>();
</script>

<template>
  <ol class="card-journal" data-test="card-journal">
    <li v-for="e in journal" :key="e.id ?? e.at">
      <time class="num" :datetime="e.at">{{ shortTime(e.at) }}</time>
      <span><b>{{ e.actor }}</b> {{ cardEntryText(e) }}</span>
    </li>
  </ol>
</template>
