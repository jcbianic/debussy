// Réglages en lecture (ADR 0012, `settings-read`) : le schéma et la configuration effective du cœur mis à la forme d'une ligne par clé.
// Seul le réel : une clé non produite par le cœur ou sans valeur servie n'a pas de ligne.
import type { EffectiveSettingsView, SettingLayer, SettingsSchemaView } from "@contract";

export type SettingRow = { key: string; label: string; doc: string; value: string; layer: SettingLayer; source: string };

// La valeur telle qu'affichée, en lecture seule : vide se dit, une liste se lit en ligne, jamais d'objet brut.
export function settingValueText(value: unknown): string {
  if (value === undefined || value === null) return "—";
  if (typeof value === "string") return value === "" ? "(vide)" : value;
  if (typeof value === "boolean") return value ? "oui" : "non";
  if (Array.isArray(value)) return value.length ? value.map(settingValueText).join(", ") : "(vide)";
  if (typeof value === "object") return JSON.stringify(value);
  return String(value);
}

// Les clés d'un groupe, dans l'ordre du schéma.
export function settingRows(schema: SettingsSchemaView, settings: EffectiveSettingsView, group: string): SettingRow[] {
  const values = new Map(settings.values.map((v) => [v.key, v]));
  return schema.keys.flatMap((k) => {
    const v = values.get(k.key);
    if (k.group !== group || !k.produced || !v) return [];
    return [{ key: k.key, label: k.label, doc: k.doc, value: settingValueText(v.value), layer: v.layer, source: v.source }];
  });
}
