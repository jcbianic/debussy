import { test } from "node:test";
import assert from "node:assert/strict";
import type { EffectiveSettingsView, SettingKeyView, SettingsSchemaView } from "@contract";
import { settingRows, settingValueText } from "./settings.ts";

const key = (k: string, extra: Partial<SettingKeyView> = {}): SettingKeyView =>
  ({ key: k, type: "string", label: `L ${k}`, doc: `D ${k}`, effect: "restart", layers: ["instance"], risk: "low", produced: true, group: "general", ...extra });
const schema: SettingsSchemaView = {
  schema: 1,
  keys: [key("INSTANCE_NAME"), key("OTHER_TAB", { group: "ext" }), key("HIDDEN", { produced: false }), key("CONSOLE2_PORT", { type: "int" }), key("NO_VALUE"), key("INSTANCE_TAGLINE")],
};
const settings: EffectiveSettingsView = {
  manifest: "legacy", orphans: [], envOverrides: ["CONSOLE2_PORT"], obsoleteEnv: [],
  // Dans un autre ordre que le schéma : c'est le schéma qui ordonne.
  values: [
    { key: "INSTANCE_TAGLINE", value: "", layer: "core", source: "guildery.conf:438", editable: false, why: "unavailable" },
    { key: "CONSOLE2_PORT", value: 3999, layer: "env", source: "env CONSOLE2_PORT", editable: false, why: "unavailable" },
    { key: "OTHER_TAB", value: "x", layer: "core", source: "guildery.conf:1", editable: false },
    { key: "HIDDEN", value: "y", layer: "core", source: "guildery.conf:2", editable: false },
    { key: "INSTANCE_NAME", value: "Mauricio", layer: "instance", source: "instance.conf:4", editable: false, why: "unavailable" },
  ],
};

test("Général : les clés du groupe dans l'ordre du schéma, avec leur source ; ni autre groupe, ni clé non produite, ni clé sans valeur", () => {
  assert.deepEqual(settingRows(schema, settings, "general"), [
    { key: "INSTANCE_NAME", label: "L INSTANCE_NAME", doc: "D INSTANCE_NAME", value: "Mauricio", layer: "instance", source: "instance.conf:4" },
    { key: "CONSOLE2_PORT", label: "L CONSOLE2_PORT", doc: "D CONSOLE2_PORT", value: "3999", layer: "env", source: "env CONSOLE2_PORT" },
    { key: "INSTANCE_TAGLINE", label: "L INSTANCE_TAGLINE", doc: "D INSTANCE_TAGLINE", value: "(vide)", layer: "core", source: "guildery.conf:438" },
  ]);
  assert.deepEqual(settingRows(schema, { ...settings, values: [] }, "general"), []);
});

test("valeur affichée : vide et absente se disent, rien d'inventé", () => {
  assert.equal(settingValueText(""), "(vide)");
  assert.equal(settingValueText(undefined), "—");
  assert.equal(settingValueText(8905), "8905");
  assert.equal(settingValueText(false), "non");
  assert.equal(settingValueText(["verify", "publish"]), "verify, publish");
  assert.equal(settingValueText([]), "(vide)");
});
