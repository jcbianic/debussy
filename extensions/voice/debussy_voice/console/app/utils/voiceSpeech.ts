// The browser's own speech recognition (Web Speech API, Chrome and Edge), the `browser` engine: no model, no route of the server, no audio
// sent by Debussy, but the browser sends it to its vendor to understand it. Opened only by a call that a gesture of the Director makes.
// What the tests replace by a `VoiceSpeech`; the real one is proved by hand (ADR 0058 amendment), a browser's service being no test's.

export interface VoiceListening {
  /** Ends the listening; what was said so far still comes, then `end`. */
  stop(): void;
  /** Ends it and drops what is pending. */
  cancel(): void;
}

export interface VoiceSpeechEvents {
  /** The microphone is open and the browser listens. */
  started(): void;
  /** A phrase the browser is sure of. */
  text(text: string): void;
  /** The browser's error name (`not-allowed`, `no-speech`, `network`…). */
  error(name: string): void;
  /** The listening is over, whatever the cause (always the last event). */
  end(): void;
}

export interface VoiceSpeech {
  /** Whether this browser can recognise speech (Firefox cannot). */
  supported(): boolean;
  start(locale: string, on: VoiceSpeechEvents): VoiceListening;
}

const LOCALES: Record<string, string> = { fr: "fr-FR", en: "en-US", de: "de-DE", es: "es-ES", it: "it-IT", pt: "pt-PT" };

/** The language the instance configured (`fr`, `auto`…) as the locale the browser asks for; `auto`: the browser's own. */
export const voiceLocale = (language: string, browserLanguage = ""): string =>
  language === "auto" ? browserLanguage || "en-US" : LOCALES[language] ?? language;

interface Recognition {
  lang: string; continuous: boolean; interimResults: boolean;
  onstart: (() => void) | null; onend: (() => void) | null;
  onresult: ((e: { resultIndex: number; results: ArrayLike<{ isFinal: boolean; 0: { transcript: string } }> }) => void) | null;
  onerror: ((e: { error: string }) => void) | null;
  start(): void; stop(): void; abort(): void;
}

const recognition = (): (new () => Recognition) | undefined => {
  const w = globalThis as unknown as { SpeechRecognition?: new () => Recognition; webkitSpeechRecognition?: new () => Recognition };
  return w.SpeechRecognition ?? w.webkitSpeechRecognition;
};

export const voiceSpeech: VoiceSpeech = {
  supported: () => !!recognition(),
  start(locale, on) {
    const rec = new (recognition()!)();
    rec.lang = locale; rec.continuous = true; rec.interimResults = false;
    rec.onstart = () => on.started();
    rec.onresult = (e) => {
      for (let i = e.resultIndex; i < e.results.length; i++) if (e.results[i]!.isFinal) on.text(e.results[i]![0].transcript);
    };
    rec.onerror = (e) => on.error(e.error);
    rec.onend = () => on.end();
    try { rec.start(); } catch { queueMicrotask(() => { on.error("failed"); on.end(); }); }
    return { stop: () => rec.stop(), cancel: () => { rec.onresult = rec.onerror = rec.onend = null; rec.abort(); } };
  },
};
