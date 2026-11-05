// Réglages › Extensions : les gestes qu'une ligne offre. Pur (aucun navigateur), testé ; le panneau n'en décide rien, il affiche.
import type { ExtensionCommand, ExtensionView } from "../../contract-guildery/extensions";
import type { ReleaseCommand } from "../../contract-guildery/releases";
import { SWITCHES, switchCommand } from "./switches.ts";

export type RowActions = {
  // Couper ou rallumer (`switch-set`) : `enabled` est l'état voulu, `label` le mot du bouton, `command` ce que la passerelle reçoit.
  switch?: { enabled: boolean; label: string; command: ReleaseCommand };
  // Pourquoi la ligne n'offre rien alors qu'elle est coupée : ce qui la tient et où le lever.
  note?: string;
};

// Le seul module que la console coupe aujourd'hui : l'interrupteur de Discord (domain/switches.SWITCHES), le même que Réglages › Interrupteurs.
export function rowActions(row: ExtensionView, commands: readonly ExtensionCommand[]): RowActions {
  if (row.id !== "discord" || !commands.includes("switch-set")) return {};
  if (row.cut === "conf") return { note: "Coupée par MODULES_OFF dans guildery.conf : seul ce fichier la rallume." };
  const enabled = row.cut === "flag";
  return { switch: { enabled, label: enabled ? SWITCHES.discord.resume : SWITCHES.discord.cut, command: switchCommand("discord", enabled) } };
}
