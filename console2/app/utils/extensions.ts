// Réglages › Extensions : les gestes qu'une ligne offre. Pur (aucun navigateur), testé ; le panneau n'en décide rien, il affiche.
import type { ExtensionCommand, ExtensionView } from "../../contract-guildery/extensions";
import type { ReleaseCommand } from "../../contract-guildery/releases";
import { SWITCHES, switchCommand } from "./switches.ts";

export type RowActions = {
  // Couper ou rallumer (`switch-set`) : `enabled` est l'état voulu, `label` le mot du bouton, `command` ce que la passerelle reçoit.
  switch?: { enabled: boolean; label: string; command: ReleaseCommand };
  // Couper ou rallumer la voix (`voice-state`) : `enabled` est l'état voulu, `label` le mot du bouton. Pas de confirmation : rien n'est effacé.
  voice?: { enabled: boolean; label: string };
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
  if (!commands.includes("voice-state")) return {};
  const enabled = row.cut === "flag";
  return { voice: { enabled, label: enabled ? "Rallumer la voix" : "Couper la voix" }, ...(enabled ? { install: false as const } : {}) };
}
