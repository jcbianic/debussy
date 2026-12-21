<script setup lang="ts">
import type { Persona, Voice } from "~/utils/persona";

const props = defineProps<{ persona?: Persona | null; voice?: Voice; side?: "left" | "right" }>();
const who = computed(() => props.voice ?? agentVoice(props.persona));
</script>

<template>
  <div class="persona" :data-side="side" data-test="persona">
    <BasePersonaFace :voice="who" />
    <div class="persona__main">
      <div class="persona__head">
        <b>{{ who.name }}</b>
        <slot name="meta" />
      </div>
      <div class="persona__body"><slot /></div>
    </div>
  </div>
</template>
