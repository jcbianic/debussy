import { test } from "node:test";
import assert from "node:assert/strict";
import type { ExtensionView } from "../../contract-guildery/extensions.ts";
import { rowActions } from "./extensions.ts";

const discord = (over: Partial<ExtensionView> = {}): ExtensionView => ({ id: "discord", label: "Discord", owner: "guildery", on: true, switchable: true, cut: null, ...over });

test("rowActions : Discord allumé offre la coupure, par le switch-set de l'interrupteur discord", () => {
  assert.deepEqual(rowActions(discord(), ["switch-set"]), {
    switch: { enabled: false, label: "Éteindre Discord", command: { kind: "switch-set", name: "discord", enabled: false } },
  });
});

test("rowActions : Discord coupé par son drapeau offre le rallumage", () => {
  assert.deepEqual(rowActions(discord({ on: false, cut: "flag" }), ["switch-set"]), {
    switch: { enabled: true, label: "Rallumer Discord", command: { kind: "switch-set", name: "discord", enabled: true } },
  });
});

test("rowActions : Discord coupé par MODULES_OFF n'offre rien et nomme guildery.conf", () => {
  const a = rowActions(discord({ on: false, cut: "conf" }), ["switch-set"]);
  assert.equal(a.switch, undefined);
  assert.match(a.note ?? "", /MODULES_OFF/);
});

test("rowActions : sans switch-set dans les commandes du cœur, rien", () => {
  assert.deepEqual(rowActions(discord(), []), {});
  assert.deepEqual(rowActions(discord(), ["voice-setup"]), {});
  assert.deepEqual(rowActions(discord({ on: false, cut: "flag" }), ["voice-setup"]), {});
});

test("rowActions : une extension sans geste (vpn, gestion-horaires) n'offre rien", () => {
  const vpn: ExtensionView = { id: "vpn", label: "VPN", owner: "guildery", on: true, switchable: true, cut: null };
  const horaires: ExtensionView = { id: "gestion-horaires", label: "Gestion des horaires", owner: "acme", on: true, switchable: false };
  assert.deepEqual(rowActions(vpn, ["switch-set"]), {});
  assert.deepEqual(rowActions(horaires, ["switch-set"]), {});
});
