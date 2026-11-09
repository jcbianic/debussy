<script setup lang="ts">
// A chat bubble: `out` what one says (on the right), `in` the answer (on the left). `wait`: not read yet; `typing`: it is working; `tone`:
// the tint of a state (a failure). An optional header line: who, when.
defineProps<{ side: "in" | "out"; head?: string; wait?: boolean; typing?: boolean; tone?: Tone }>();
</script>

<template>
  <div class="bubble" :data-side="side" :data-wait="wait || undefined" :data-tone="tone">
    <small v-if="head" class="bubble__head">{{ head }}</small>
    <slot />
    <span v-if="typing" class="bubble__typing" role="status" aria-label="En cours"><i /><i /><i /></span>
  </div>
</template>
