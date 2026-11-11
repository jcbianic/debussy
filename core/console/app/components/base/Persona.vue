<script setup lang="ts">
// Who speaks: its face, round, to the left (its initial while it has none, or its image does not load), and to its right its name and
// function, then the `meta` slot (the time, the work), above what it says (the default slot, a bubble). Nobody known (`persona` null)
// is a generic agent; `voice` says who speaks when it is not an agent (the Director, the engine). `side` right: a message that goes
// to the agent, the face at the right. Presenter: the read of the persona is the page's.
import type { Persona, Voice } from "~/utils/persona";

const props = defineProps<{ persona?: Persona | null; voice?: Voice; side?: "left" | "right" }>();
const who = computed(() => props.voice ?? agentVoice(props.persona));
const broken = ref(false);
watch(() => who.value.face, () => { broken.value = false; });
</script>

<template>
  <div class="persona" :data-side="side" data-test="persona">
    <img v-if="who.face && !broken" class="persona__face" :src="who.face" alt="" @error="broken = true">
    <span v-else class="persona__face persona__initial" aria-hidden="true">{{ who.name.charAt(0).toUpperCase() }}</span>
    <div class="persona__main">
      <div class="persona__head">
        <b>{{ who.name }}</b>
        <span v-if="who.function">· {{ who.function }}</span>
        <slot name="meta" />
      </div>
      <div class="persona__body"><slot /></div>
    </div>
  </div>
</template>
