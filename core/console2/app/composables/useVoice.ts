import { providesFeature } from "../utils/features";
import { createPcmStream, voiceFailure } from "../utils/voice";

// L'extension Voix (guildery_voice.service, relayée par /api/voice/*) : dictée du brouillon et lecture à voix haute d'un message de Guildery.
// Rien n'est gardé : l'enregistrement part au cœur et n'existe plus ensuite, l'audio lu passe par la mémoire de la page.
const HEADERS = { "X-Guildery": "1" };
const MAX_DICTATION_MS = 170_000;   // bin/voice refuse plus de 3 min (413)
const WARM_EVERY_MS = 5 * 60_000;

// Le micro et le haut-parleur n'existent que dans le navigateur, et le micro seulement en contexte sécurisé (HTTPS ou localhost).
export function useVoice() {
  const snapshot = useGateway().snapshot;
  // Annoncée par le cœur (`features` nomme « voice ») ; la dictée en plus demande un micro.
  const available = computed(() => providesFeature(snapshot.value, "voice"));
  const canDictate = computed(() => available.value && import.meta.client && !!navigator.mediaDevices?.getUserMedia && typeof MediaRecorder !== "undefined");
  return { available, canDictate };
}

// La dictée : un clic démarre l'enregistrement, le suivant l'arrête et rend le texte (`onText`), que la page met dans le brouillon.
export function useDictation(onText: (text: string) => void) {
  const recording = ref(false);
  const busy = ref(false);
  const error = ref("");
  let recorder: MediaRecorder | undefined;
  let limit: ReturnType<typeof setTimeout> | undefined;

  async function transcribe(blob: Blob) {
    busy.value = true;
    try {
      const response = await fetch("/api/voice/transcribe", { method: "POST", headers: { ...HEADERS, "Content-Type": blob.type.split(";")[0] || "audio/webm" }, body: blob });
      if (!response.ok) { error.value = await voiceFailure(response); return; }
      const text = ((await response.json()) as { text?: string }).text?.trim();
      if (text) onText(text); else error.value = L.voice.empty;
    } catch (e) {
      error.value = (e as Error).message;
    } finally { busy.value = false; }
  }

  async function toggle() {
    if (recording.value) { recorder?.stop(); return; }
    if (busy.value) return;
    error.value = "";
    let stream: MediaStream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    } catch (e) {
      error.value = (e as DOMException).name === "NotAllowedError" ? L.voice.micDenied : L.voice.noMic;
      return;
    }
    const parts: Blob[] = [];
    recorder = new MediaRecorder(stream);
    recorder.ondataavailable = (e) => { if (e.data.size) parts.push(e.data); };
    recorder.onstop = () => {
      clearTimeout(limit);
      stream.getTracks().forEach((t) => t.stop());   // le micro est rendu : le voyant du navigateur s'éteint
      recording.value = false;
      void transcribe(new Blob(parts, { type: recorder?.mimeType || "audio/webm" }));
    };
    recorder.start();
    recording.value = true;
    limit = setTimeout(() => recorder?.state === "recording" && recorder.stop(), MAX_DICTATION_MS);
  }

  onBeforeUnmount(() => { clearTimeout(limit); if (recorder?.state === "recording") { recorder.onstop = null; recorder.stop(); recorder.stream.getTracks().forEach((t) => t.stop()); } });
  return { recording, busy, error, toggle };
}

export type ReadingRequest = { thread: string; message: string } | { sample: true; voice?: string };
const keyOf = (r: ReadingRequest) => ("sample" in r ? `sample:${r.voice ?? ""}` : `${r.thread}/${r.message}`);

// La lecture à voix haute : une seule à la fois dans toute la console (la v1 et le cœur n'en servent qu'une). Le flux WAV est joué phrase après
// phrase à mesure qu'il arrive ; `stop` coupe la connexion, le cœur vide alors ce qui reste de la synthèse.
const reading = () => ({ key: useState<string>("voice-reading", () => ""), loading: useState("voice-loading", () => false) });
let stopReading: (() => void) | undefined;
let warmedAt = 0;

export function useReading() {
  const { key, loading } = reading();
  const toast = useToast();
  const fail = (description: string) => toast.add({ title: L.voice.failed, description, icon: "i-lucide-triangle-alert", color: "error" });

  function warm() {   // la voix chargée avant le clic (le premier mot vient en ~0,1 s au lieu de quelques secondes) ; sans attendre ni échouer bruyamment
    if (Date.now() - warmedAt < WARM_EVERY_MS) return;
    warmedAt = Date.now();
    void fetch("/api/voice/warm", { method: "POST", headers: { ...HEADERS, "Content-Type": "application/json" }, body: "{}" }).catch(() => {});
  }

  async function toggle(request: ReadingRequest) {
    const mine = keyOf(request);
    const was = key.value;
    stopReading?.();
    if (was === mine) return;   // le même bouton : arrêter
    key.value = mine; loading.value = true;
    const abort = new AbortController();
    const ctx = new AudioContext();
    const done = () => { if (key.value === mine) { key.value = ""; loading.value = false; } void ctx.close().catch(() => {}); };
    stopReading = () => { abort.abort(); done(); stopReading = undefined; };
    try {
      const response = await fetch("/api/voice/speak", { method: "POST", headers: { ...HEADERS, "Content-Type": "application/json" }, body: JSON.stringify(request), signal: abort.signal });
      if (!response.ok || !response.body) { fail(await voiceFailure(response)); done(); return; }
      const pcm = createPcmStream();
      const reader = response.body.getReader();
      let at = ctx.currentTime + 0.05;
      let last: AudioBufferSourceNode | undefined;
      for (;;) {
        const { value, done: end } = await reader.read();
        if (end) break;
        const samples = pcm.push(value);
        if (!samples.length || pcm.rate === undefined) continue;
        loading.value = false;
        const buffer = ctx.createBuffer(1, samples.length, pcm.rate);
        buffer.copyToChannel(samples, 0);
        const source = ctx.createBufferSource();
        source.buffer = buffer; source.connect(ctx.destination);
        at = Math.max(at, ctx.currentTime); source.start(at); at += buffer.duration; last = source;
      }
      if (last) last.onended = () => { if (key.value === mine) done(); }; else done();
    } catch (e) {
      if (!abort.signal.aborted) { fail((e as Error).message); done(); }   // un flux coupé par le cœur : la lecture a échoué, pas fini
    }
  }
  return { key, loading, toggle, warm };
}
