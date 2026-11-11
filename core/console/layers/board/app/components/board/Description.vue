<script setup lang="ts">
// A board's description, folded to a few lines until the reader asks for the rest; the fold is the CSS's. A short one has no button.
const props = defineProps<{ text: string }>();
const SHORT = 160;  // below it the text fits the folded lines
const open = ref(false);
const long = computed(() => props.text.length > SHORT || props.text.includes("\n"));
</script>

<template>
  <div v-if="text" class="board-description">
    <p class="board-description__text" :data-open="open || undefined" data-test="board-description">{{ text }}</p>
    <button v-if="long" type="button" class="board-description__toggle" :aria-expanded="open" data-test="board-description-toggle" @click="open = !open">{{ open ? "Voir moins" : "Voir plus" }}</button>
  </div>
</template>
