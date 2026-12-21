<script setup lang="ts">
import type { Persona, Voice } from "~/utils/persona";

const props = withDefaults(defineProps<{ persona?: Persona | null; voice?: Voice; alt?: string; size?: "xs" | "s" | "m" | "l" | "xl" }>(), { size: "l", persona: undefined, voice: undefined, alt: undefined });
const logo = computed(() => !props.voice && !props.persona);
const who = computed(() => props.voice ?? agentVoice(props.persona));
const broken = ref(false);
watch(() => who.value.face, () => { broken.value = false; });

// An error that happened before the hydration never reaches `@error`: an image already complete then is decoded, and a rejection is an error.
// (Not `naturalWidth === 0`: a face may be an `.svg`, which may have no intrinsic width.)
const image = ref<HTMLImageElement | null>(null);
onMounted(() => { const img = image.value; if (img?.complete) img.decode?.().catch(() => { broken.value = true; }); });
</script>

<template>
  <img v-if="who.face && !broken" ref="image" class="persona__face" :class="[`persona__face--${size}`, { persona__logo: logo }]" :src="who.face" :alt="alt ?? (logo ? who.name : '')" @error="broken = true">
  <span v-else class="persona__face persona__initial" :class="`persona__face--${size}`" aria-hidden="true">{{ initialOf(who.name) }}</span>
</template>
