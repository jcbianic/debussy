// Dictation, from the gesture to the text in the field (ADR 0058): what the Director sees (`state`, `message`, where to draw it) and what
// the gesture does (`toggle`, `download`). The microphone is opened by `toggle` alone, and closed when the Director stops, when the field
// loses the focus (the page changing included: the active field is then none), when the tab is hidden, and at the longest dictation the
// server allows (`/limits`). Nothing polls: the status is read when the layer is up, and again when a field takes the focus while something
// is missing; the text is written where the caret is, as typed, and nothing is ever sent or validated.
import type { TextField } from "~/utils/fields";
import type { Schemas } from "~/utils/gateway.gen";
import type { VoiceCapture, VoiceRecording } from "../utils/voiceCapture";
import { voiceFailure, voiceSpaced, voiceSpeechFailure, type VoiceEngine, type VoiceReadiness, type VoiceState, VOICE_STARTABLE } from "../utils/voiceState";
import { voiceLocale, type VoiceListening, type VoiceSpeech } from "../utils/voiceSpeech";
import { VOICE_RATE, voiceWav } from "../utils/voiceWav";

const AT_REST: readonly VoiceState[] = ["unknown", "ready", "no-engine", "no-model", "downloading", "unsupported"];   // no dictation under way: the status may say more
const MISSING: readonly VoiceState[] = ["unknown", "no-engine", "no-model", "downloading", "unsupported"];   // read again when a field takes the focus

export function useDictation(field: Readonly<Ref<TextField | null>>, capture: VoiceCapture, speech?: VoiceSpeech) {
  const gateway = useGateway();
  const state = shallowRef<VoiceState>(capture.supported() || speech?.supported() ? "unknown" : "off");
  let engine: VoiceEngine = "local";   // the instance's choice, read with the status
  let language = "fr";
  let listening: VoiceListening | undefined;   // the browser engine's, as `recording` is the local one's
  const message = shallowRef("");
  const place = shallowRef<{ top: string; left: string } | undefined>();
  let run = 0;   // one per dictation; what a dropped one finds changed when its microphone or its answer comes back
  let recording: VoiceRecording | undefined;
  let target: TextField | undefined;
  let timer: ReturnType<typeof setTimeout> | undefined;
  let reading = false;
  let longest = 60;   // seconds; the server's own, read with the status (`/limits`)

  async function read() {
    if (state.value === "off" || reading) return;
    reading = true;
    try {
      const status = await gateway<{ state: VoiceReadiness; engine?: VoiceEngine; language?: string }>("/api/voice/status");
      engine = status.engine ?? "local"; language = status.language ?? "fr";
      if (engine === "browser" && !speech?.supported()) { if (AT_REST.includes(state.value)) state.value = "unsupported"; return; }
      if (engine === "local" && !capture.supported()) { state.value = "off"; return; }
      const seconds = (await gateway<Schemas["Limits"]>("/api/limits")).extensions.voice?.audio_seconds;
      if (seconds) longest = seconds;
      if (AT_REST.includes(state.value)) state.value = status.state === "no-model" && state.value === "downloading" ? "downloading" : status.state;
    } catch (error) {
      // 404: the route is not there (the extension is off or at fault): nothing is drawn, ever; any other: asked again at the next field
      if ((error as { statusCode?: number }).statusCode === 404) state.value = "off";
    } finally { reading = false; }
  }

  /** Drops what is being recorded: the microphone is closed, nothing is sent. A transcription already asked for goes on. */
  function cancel() {
    if (state.value !== "opening" && state.value !== "listening") return;
    run++; clearTimeout(timer); recording?.cancel(); recording = undefined; listening?.cancel(); listening = undefined;
    state.value = "ready"; message.value = "";
  }

  async function begin() {
    if (!field.value) return;
    const mine = ++run;
    target = field.value; message.value = ""; state.value = "opening";
    if (engine === "browser") { listenWith(mine, target); return; }
    let started: VoiceRecording;
    try { started = await capture.start(); } catch (error) {
      if (mine !== run) return;
      const refused = ["NotAllowedError", "SecurityError"].includes((error as Error).name);
      state.value = refused ? "denied" : "failed";
      message.value = refused ? "" : "Aucun micro n'a pu être ouvert.";
      return;
    }
    if (mine !== run) { started.cancel(); return; }   // the Director left the field while the browser asked for the microphone
    recording = started; state.value = "listening";
    timer = setTimeout(() => void finish(), longest * 1000);
  }

  /** Written where the text was dictated, if the field is still there, as typed; the same for both engines. */
  function deliver(into: TextField | undefined, said: string) {
    if (!into?.isConnected || into.disabled || into.readOnly) return;
    const before = into.value.slice(0, into.selectionStart ?? into.value.length);
    writeField(into, voiceSpaced(before, said.trim()));
  }

  /** The browser engine: it listens and gives phrases as it is sure of them; each is written at the caret, nothing goes to the server. */
  function listenWith(mine: number, into: TextField) {
    let heard = false;
    const ended = () => {
      clearTimeout(timer); listening = undefined;
      if (state.value !== "listening" && state.value !== "opening") return;   // an error already said what happened
      state.value = heard ? "ready" : "failed";
      if (!heard) message.value = "Aucune parole reconnue.";
    };
    listening = speech!.start(voiceLocale(language, navigator.language), {
      started: () => { if (mine !== run) return; state.value = "listening"; timer = setTimeout(() => listening?.stop(), longest * 1000); },
      text: (said) => { if (mine !== run || !said.trim()) return; heard = true; deliver(into, said); },
      error: (name) => { if (mine === run) ({ state: state.value, message: message.value } = voiceSpeechFailure(name)); },
      end: () => { if (mine === run) ended(); },
    });
  }

  async function finish() {
    if (engine === "browser") { listening?.stop(); return; }
    const mine = run, said = recording, into = target;
    if (!said || state.value !== "listening") return;
    clearTimeout(timer); recording = undefined; state.value = "transcribing";
    try {
      const heard = await said.stop();
      const body = new Blob([voiceWav(heard.subarray(0, longest * VOICE_RATE))], { type: "audio/wav" });
      const answer = await gateway<{ text: string }>("/api/voice/transcriptions", { method: "POST", body, headers: { "content-type": "audio/wav" } });
      if (mine !== run) return;
      state.value = "ready";
      if (!answer.text.trim()) { state.value = "failed"; message.value = "Aucune parole reconnue."; return; }
      deliver(into, answer.text);
    } catch (error) {
      if (mine !== run) return;
      ({ state: state.value, message: message.value } = voiceFailure(error));
    }
  }

  /** The gesture on the microphone: starts a dictation, or ends the one that listens. */
  function toggle() {
    if (state.value === "listening") void finish();
    else if (VOICE_STARTABLE.includes(state.value)) void begin();
  }

  /** The gesture on « Télécharger le modèle »: the route puts the fetch in the queue; the console says so and does not wait for it. */
  async function download() {
    if (state.value !== "no-model") return;
    try { await gateway("/api/voice/model", { method: "POST" }); state.value = "downloading"; } catch (error) {
      const { state: next, message: why } = voiceFailure(error);
      const code = (error as { data?: { code?: string } }).data?.code;
      if (code === "DOWNLOADING") state.value = "downloading"; else if (code === "MODEL_PRESENT") void read(); else { state.value = next; message.value = why; }
    }
  }

  const measure = () => {
    const box = field.value?.getBoundingClientRect();
    place.value = box ? { top: `${box.top + 4}px`, left: `${box.right - 28}px` } : undefined;
  };
  let frame: number | undefined;
  const follow = () => { if (frame === undefined) frame = requestAnimationFrame(() => { frame = undefined; measure(); }); };
  const hidden = () => { if (document.hidden) cancel(); };

  watch(field, (now) => {
    if (state.value === "failed" || state.value === "denied" || state.value === "busy") { state.value = "ready"; message.value = ""; }
    if (now !== target || !now) cancel();
    measure();
    if (now && MISSING.includes(state.value)) void read();
  });
  watch(() => !!field.value, (on) => {   // while a field is active, the place follows the page's scrolling and the window's size
    if (on) { window.addEventListener("scroll", follow, { capture: true, passive: true }); window.addEventListener("resize", follow); }
    else { window.removeEventListener("scroll", follow, { capture: true }); window.removeEventListener("resize", follow); }
  });
  document.addEventListener("visibilitychange", hidden);
  onScopeDispose(() => {
    cancel(); document.removeEventListener("visibilitychange", hidden);
    window.removeEventListener("scroll", follow, { capture: true }); window.removeEventListener("resize", follow);
  });
  void read();

  return { state, message, place, toggle, download };
}
