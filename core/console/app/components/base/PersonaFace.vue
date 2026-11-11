<script setup lang="ts">
// A persona's face, round: its image, or the initial of its name while it has none or its image does not load. The one drawing of it
// (BasePersona and the board's master pill share it); `small` is the pill's size. Presenter.
import type { Persona } from "~/utils/persona";

const props = defineProps<{ persona: Persona | null; small?: boolean }>();
const broken = ref(false);
watch(() => props.persona?.id, () => { broken.value = false; });
</script>

<template>
  <img v-if="persona?.has_face && !broken" class="persona__face" :class="{ 'persona__face--s': small }" :src="agentFaceUrl(persona.id)" alt="" @error="broken = true">
  <span v-else class="persona__face persona__initial" :class="{ 'persona__face--s': small }" aria-hidden="true">{{ personaInitial(persona) }}</span>
</template>
