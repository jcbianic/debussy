<script setup lang="ts">
// The microphone near the text field being typed in, and what is said of the dictation: a presenter, props in, `toggle` and `download` out.
// A pointer down does not take the focus: the field would be lost before the click lands, and with it the dictation.
import { VOICE_STARTABLE, voiceText, type VoiceState } from "../utils/voiceState.ts";

const props = defineProps<{ state: VoiceState; message: string; place?: { top: string; left: string } }>();
defineEmits<{ toggle: []; download: [] }>();

const said = computed(() => voiceText(props.state, props.message));
const mic = computed(() => VOICE_STARTABLE.includes(props.state) || ["opening", "listening", "transcribing"].includes(props.state));
</script>

<template>
  <div v-if="place && state !== 'off' && state !== 'unknown'" class="voice" :style="place" :data-state="state" data-test="voice">
    <button v-if="mic" type="button" class="voice__mic" :class="{ 'voice__mic--on': state === 'listening' }" data-test="voice-mic"
            :disabled="state === 'opening' || state === 'transcribing'"
            :aria-label="state === 'listening' ? 'Arrêter la dictée' : 'Dicter'" :aria-pressed="state === 'listening'"
            @pointerdown.prevent.stop @click="$emit('toggle')">
      <svg v-if="state === 'listening'" viewBox="0 0 24 24" width="14" height="14" aria-hidden="true"><rect x="6" y="6" width="12" height="12" rx="2" fill="currentColor" /></svg>
      <svg v-else viewBox="0 0 24 24" width="14" height="14" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
        <rect x="9" y="3" width="6" height="11" rx="3" /><path d="M5 11a7 7 0 0 0 14 0M12 18v3" />
      </svg>
    </button>
    <p v-if="said" class="voice__note" role="status" data-test="voice-note">
      {{ said }}
      <button v-if="state === 'no-model'" type="button" class="voice__download" data-test="voice-download" @pointerdown.prevent.stop @click="$emit('download')">
        Télécharger le modèle
      </button>
    </p>
  </div>
</template>
