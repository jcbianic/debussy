// Réglages › Extensions : les gestes qu'une ligne offre. Pur (aucun navigateur), testé ; le panneau n'en décide rien, il affiche.
import type { ExtensionCommand, ExtensionView, VoiceExtView } from "../../contract-guildery/extensions";
import type { ReleaseCommand } from "../../contract-guildery/releases";
import { SWITCHES, switchCommand } from "./switches.ts";

export type RowActions = {
  // Couper ou rallumer (`switch-set`) : `enabled` est l'état voulu, `label` le mot du bouton, `command` ce que la passerelle reçoit.
  switch?: { enabled: boolean; label: string; command: ReleaseCommand };
  // Couper ou rallumer la voix (`voice-state`) : `enabled` est l'état voulu, `label` le mot du bouton. Pas de confirmation : rien n'est effacé.
  voice?: { enabled: boolean; label: string };
  // Désinstaller la voix (`voice-remove`) : `label` le mot du bouton, `confirm` ce que la confirmation dit (le dossier et plusieurs Go effacés).
  remove?: { label: string; confirm: string };
  // `false` : la ligne n'offre pas l'installation (la voix est coupée : la rallumer d'abord).
  install?: false;
  // Pourquoi la ligne n'offre rien alors qu'elle est coupée : ce qui la tient et où le lever.
  note?: string;
};

// Les modules que la console coupe : Discord (l'interrupteur de domain/switches.SWITCHES, le même que Réglages › Interrupteurs) et la voix
// (le drapeau VOICE_OFF, `voice-state`).
export function rowActions(row: ExtensionView, commands: readonly ExtensionCommand[]): RowActions {
  if (row.id === "voix") return voiceActions(row, commands);
  if (row.id !== "discord" || !commands.includes("switch-set")) return {};
  if (row.cut === "conf") return { note: "Coupée par MODULES_OFF dans guildery.conf : seul ce fichier la rallume." };
  const enabled = row.cut === "flag";
  return { switch: { enabled, label: enabled ? SWITCHES.discord.resume : SWITCHES.discord.cut, command: switchCommand("discord", enabled) } };
}

function voiceActions(row: ExtensionView, commands: readonly ExtensionCommand[]): RowActions {
  if (!commands.includes("voice-state")) return removeAction(row, commands);
  const enabled = row.cut === "flag";
  return { voice: { enabled, label: enabled ? "Rallumer la voix" : "Couper la voix" }, ...(enabled ? { install: false as const } : {}), ...removeAction(row, commands) };
}

// La désinstallation : offerte si quelque chose est installé (dictée ou lecture) et qu'aucune installation ne tourne ; voix allumée ou coupée.
function removeAction(row: ExtensionView, commands: readonly ExtensionCommand[]): Pick<RowActions, "remove"> {
  const v = row.voice;
  if (!v || !commands.includes("voice-remove") || !(v.dictation || v.reading) || v.setup.state === "running") return {};
  return { remove: { label: "Désinstaller la voix", confirm: `Supprimer ce que la voix a installé dans ${v.dir || "VOICE_DIR"} : environnement Python, modèle Whisper et voix Piper, plusieurs Go. Il faudra réinstaller la voix pour dicter ou écouter de nouveau.` } };
}

// L'encart de la sortie de l'installation : en cours ou en échec, toujours ; « terminée » seulement tant que quelque chose est installé (après une
// désinstallation dans le même processus, la passerelle garde l'état done : l'encart ne doit pas contredire la ligne « non installée »).
export function setupShown(voice: VoiceExtView): boolean {
  const s = voice.setup.state;
  return s === "running" || s === "failed" || (s === "done" && (voice.dictation || voice.reading));
}
