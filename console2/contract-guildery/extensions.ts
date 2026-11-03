// Les extensions de l'instance (extension Guildery, `GET /api/extensions`, console2/gateway/guildery_gateway/extensions.py) : les modules de
// operating/modules.json et, pour la voix, ce que `bin/voice status` dit. L'installation se lance par `POST /api/voice/setup`.
export type VoiceSetupState = "idle" | "running" | "done" | "failed";
export type VoiceExtView = {
  dir: string;               // où la voix s'installe (VOICE_DIR de bin/voice)
  dictation: boolean;        // Whisper installé
  reading: boolean;          // Piper et ses trois voix installés
  gpu: string;               // pourquoi le GPU ne peut pas prendre un travail maintenant, ou ""
  error?: string;            // bin/voice n'a pas répondu
  setup: { state: VoiceSetupState; tail: string[] };   // l'installation : jamais lancée, en cours, finie, en échec ; les dernières lignes de sa sortie
};
export type ExtensionView = { id: string; label: string; owner: string; on: boolean; switchable: boolean; voice?: VoiceExtView };
export type ExtensionsView = { rev: string; at: string; extensions: ExtensionView[]; commands: "voice-setup"[] };
