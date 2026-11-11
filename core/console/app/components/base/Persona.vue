<script setup lang="ts">
// Who speaks: its face, round, to the left (its initial while it has none, or its image does not load), and to its right its name and
// function, then the `meta` slot (the time, the work), above what it says (the default slot, a bubble). Nobody known (`persona` null)
// is a generic agent. Presenter: the read of the persona is the page's.
import type { Persona } from "~/utils/persona";

defineProps<{ persona: Persona | null }>();
</script>

<template>
  <div class="persona" data-test="persona">
    <BasePersonaFace :persona="persona" />
    <div class="persona__main">
      <div class="persona__head">
        <b>{{ personaName(persona) }}</b>
        <span v-if="persona?.function">· {{ persona.function }}</span>
        <slot name="meta" />
      </div>
      <div class="persona__body"><slot /></div>
    </div>
  </div>
</template>
