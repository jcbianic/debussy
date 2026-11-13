<script setup lang="ts">
// What the layout draws over the page (`provideOverlay`): the presenter, in the body, past the shell's stacking context: a field in a dialog
// (Nuxt UI's modal is a portal of the body) would hide the microphone otherwise. It holds the dictation the plugin made and relays it.
import DictationButton from "./DictationButton.vue";
import type { useDictation } from "../composables/useDictation";

defineProps<{ dictation: ReturnType<typeof useDictation> }>();
</script>

<template>
  <Teleport to="body">
    <DictationButton :state="dictation.state.value" :message="dictation.message.value" :place="dictation.place.value"
                     @toggle="dictation.toggle" @download="dictation.download" />
  </Teleport>
</template>
