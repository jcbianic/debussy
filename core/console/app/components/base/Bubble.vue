<script setup lang="ts">
// Une bulle de messagerie : `out` ce que l'on dit (à droite), `in` la réponse (à gauche). `wait` : pas encore lu ; `typing` : ça travaille ;
// `tone` : la teinte d'un état (un échec). Une ligne d'en-tête facultative : qui, quand.
defineProps<{ side: "in" | "out"; head?: string; wait?: boolean; typing?: boolean; tone?: Tone }>();
</script>

<template>
  <div class="bubble" :data-side="side" :data-wait="wait || undefined" :data-tone="tone">
    <small v-if="head" class="bubble__head">{{ head }}</small>
    <slot />
    <span v-if="typing" class="bubble__typing" role="status" aria-label="En cours"><i /><i /><i /></span>
  </div>
</template>
