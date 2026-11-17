// What Voice's layer does once the console is up (ADR 0058): draws the microphone near the active field, and gives its command an act.
// In the browser only, and only where it can record: elsewhere nothing is drawn, no status is read, no command is offered.
import DictationOverlay from "../components/DictationOverlay.vue";
import { useDictation } from "../composables/useDictation";
import { voiceBrowser } from "../utils/voiceCapture";
import { voiceSpeech } from "../utils/voiceSpeech";
import { VOICE_STARTABLE } from "../utils/voiceState";

export default defineNuxtPlugin(() => {
  if (import.meta.server || !(voiceBrowser.supported() || voiceSpeech.supported())) return;
  const field = useActiveField();
  const dictation = useDictation(field, voiceBrowser, voiceSpeech);
  provideOverlay(defineComponent({ setup: () => () => h(DictationOverlay, { dictation }) }));
  const { state } = dictation;
  const ready = () => !!field.value && (state.value === "listening" || VOICE_STARTABLE.includes(state.value));
  provideExtensionActs(() => ({ "voice.dictate": ready() ? dictation.toggle : undefined }));
});
