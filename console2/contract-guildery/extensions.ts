// Les extensions de l'instance (extension Guildery, `GET /api/extensions`, console2/gateway/guildery_gateway/extensions.py) : les modules de
// operating/modules.json et, pour la voix, ce que `bin/voice status` dit. L'installation se lance par `POST /api/voice/setup`, la coupure et le rallumage par `POST /api/voice/state` {enabled}, la désinstallation par `POST /api/voice/remove`.
export type VoiceSetupState = "idle" | "running" | "done" | "failed";
export type VoiceExtView = {
  dir: string;               // où la voix s'installe (VOICE_DIR de bin/voice)
  dictation: boolean;        // Whisper installé
  reading: boolean;          // Piper et ses trois voix installés
  gpu: string;               // pourquoi le GPU ne peut pas prendre un travail maintenant, ou ""
  error?: string;            // bin/voice n'a pas répondu
  setup: { state: VoiceSetupState; tail: string[] };   // l'installation : jamais lancée, en cours, finie, en échec ; les dernières lignes de sa sortie
};
// `cut` (modules à interrupteur, et la voix : VOICE_OFF) : ce qui coupe l'extension. "flag" : le drapeau de operating/ (la console le rallume par `switch-set`, ou `voice-state` pour la voix) ;
// "conf" : MODULES_OFF de guildery.conf (seul guildery.conf rallume, même si le drapeau tient aussi) ; null : rien.
export type ExtensionCut = "flag" | "conf" | null;
export type ExtensionView = { id: string; label: string; owner: string; on: boolean; switchable: boolean; cut?: ExtensionCut; voice?: VoiceExtView };
export type ExtensionCommand = "voice-setup" | "voice-state" | "voice-remove" | "switch-set";
// La section de la barre déclarée par l'instance (`operating/sidebar.json` de l'instance, sidebar.py ; annoncée par `Snapshot.features` « sidebar ») :
// son titre, son icône Lucide et ses liens. Un lien de contexte vise `/board/production?context=<id>` et porte `context` ; un lien de page, sa route.
export type SidebarLinkView = { label: string; to: string; context?: string };
export type SidebarView = { title: string; icon: string; links: SidebarLinkView[] };
export type ExtensionsView = { rev: string; at: string; extensions: ExtensionView[]; commands: ExtensionCommand[]; sidebar?: SidebarView };
