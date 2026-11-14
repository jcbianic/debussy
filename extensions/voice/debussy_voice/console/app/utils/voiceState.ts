// What dictation can be, and what is said of it (pure; tested by `pnpm test`). The words are the console's, in French; the server's own
// refusals come with theirs (`detail`), also in French, and are shown as they are.

/** `off`: nothing is drawn (the route is not there, or the browser cannot record); `unknown`: the status is not read yet or could not be;
 * `ready`: the microphone may be asked for; the states between are what a dictation goes through; `denied`, `busy`, `failed` end one. */
export type VoiceState = "off" | "unknown" | "ready" | "opening" | "listening" | "transcribing"
  | "denied" | "busy" | "failed" | "no-engine" | "no-model" | "downloading";

/** What the status route answers. */
export type VoiceReadiness = "ready" | "no-engine" | "no-model";

/** The states in which a gesture on the microphone starts a dictation (a failed one is tried again). */
export const VOICE_STARTABLE: readonly VoiceState[] = ["ready", "denied", "busy", "failed"];

const TEXTS: Partial<Record<VoiceState, string>> = {
  opening: "En attente de l'autorisation du micro…",
  listening: "J'écoute : cliquez pour arrêter.",
  transcribing: "Transcription…",
  denied: "Micro refusé : autorisez-le dans le navigateur, puis réessayez.",
  "no-engine": "Dictée indisponible : le moteur de reconnaissance n'est pas installé (faster-whisper).",
  "no-model": "Dictée indisponible : le modèle de reconnaissance n'est pas téléchargé.",
  downloading: "Téléchargement du modèle lancé : suivez-le dans la File, puis revenez dans un champ.",
};

/** What is said near the field in `state`; `message` is the server's own words for `busy` and `failed`. */
export function voiceText(state: VoiceState, message = ""): string {
  if (state === "busy" || state === "failed") return message || (state === "busy" ? "Une transcription est déjà en cours." : "La dictée a échoué.");
  return TEXTS[state] ?? "";
}

/** What a failed request to the voice routes means: the state to show and the server's words, from an error as `$fetch` throws it. */
export function voiceFailure(error: unknown): { state: VoiceState; message: string } {
  const { statusCode, data } = error as { statusCode?: number; data?: { code?: string; detail?: string } };
  const message = data?.detail ?? "";
  if (statusCode === 404 && data?.code === "ENGINE") return { state: "no-engine", message };
  if (statusCode === 404 && data?.code === "MODEL") return { state: "no-model", message };
  if (statusCode === 409 && data?.code === "BUSY") return { state: "busy", message };
  return { state: "failed", message };
}

/** `text` as it goes after `before` in a field: a space between them unless the field is empty there or already ends with one. */
export const voiceSpaced = (before: string, text: string): string => (before === "" || /\s$/.test(before) ? text : ` ${text}`);
