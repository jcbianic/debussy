import { test } from "node:test";
import assert from "node:assert/strict";
import type { ExtensionView, VoiceExtView } from "../../contract-guildery/extensions.ts";
import { parseExtensionCommand } from "../../contract-guildery/switches.ts";
import { rowActions, setupShown } from "./extensions.ts";
import { switchCommand } from "./switches.ts";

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

test("rowActions : gestion-horaires n'offre rien", () => {
  const horaires: ExtensionView = { id: "gestion-horaires", label: "Gestion des horaires", owner: "acme", on: true, switchable: false };
  assert.deepEqual(rowActions(horaires, ["switch-set"]), {});
});

const vpn = (over: Partial<ExtensionView> = {}): ExtensionView => ({ id: "vpn", label: "VPN", owner: "guildery", on: true, switchable: true, cut: null, ...over });

test("rowActions : le VPN allumé offre de couper l'accès distant, avec une confirmation", () => {
  const a = rowActions(vpn(), ["switch-set"]);
  assert.deepEqual(a.switch, {
    enabled: false, label: "Couper l'accès distant", command: { kind: "switch-set", name: "vpn", enabled: false }, confirm: a.switch?.confirm,
  });
  assert.match(a.switch?.confirm ?? "", /tu seras coupé : rouvre sur le LAN ou par Discord/i);
});

test("rowActions : le VPN coupé par le drapeau offre de rouvrir, sans confirmation", () => {
  assert.deepEqual(rowActions(vpn({ on: false, cut: "flag" }), ["switch-set"]), {
    switch: { enabled: true, label: "Rouvrir", command: { kind: "switch-set", name: "vpn", enabled: true } },
  });
});

test("rowActions : le VPN coupé par MODULES_OFF n'offre rien et dit où le lever", () => {
  const a = rowActions(vpn({ on: false, cut: "conf" }), ["switch-set"]);
  assert.equal(a.switch, undefined);
  assert.match(a.note ?? "", /MODULES_OFF/);
});

test("la commande switch-set du VPN passe le contrat", () => {
  assert.deepEqual(parseExtensionCommand(switchCommand("vpn", false)), { kind: "switch-set", name: "vpn", enabled: false });
});

const voix = (over: Partial<ExtensionView> = {}): ExtensionView => ({ id: "voix", label: "Voix", owner: "guildery", on: true, switchable: true, cut: null, ...over });

test("rowActions : la voix allumée offre « Couper la voix »", () => {
  assert.deepEqual(rowActions(voix(), ["voice-setup", "voice-state", "switch-set"]), { voice: { enabled: false, label: "Couper la voix" } });
});

test("rowActions : la voix coupée offre « Rallumer la voix » et pas l'installation (rallumer d'abord)", () => {
  assert.deepEqual(rowActions(voix({ on: false, cut: "flag" }), ["voice-setup", "voice-state"]), { voice: { enabled: true, label: "Rallumer la voix" }, install: false });
});

test("rowActions : sans voice-state dans les commandes du cœur, la voix n'offre rien", () => {
  assert.deepEqual(rowActions(voix(), []), {});
  assert.deepEqual(rowActions(voix(), ["voice-setup", "switch-set"]), {});
  assert.deepEqual(rowActions(voix({ on: false, cut: "flag" }), ["voice-setup"]), {});
});

test("rowActions : la voix n'emprunte pas le switch-set de Discord", () => {
  assert.equal(rowActions(voix(), ["switch-set", "voice-state"]).switch, undefined);
  assert.equal(rowActions(discord(), ["voice-state"]).voice, undefined);
});

const installed = (over: Partial<VoiceExtView> = {}): VoiceExtView => ({ dir: "/data/voice", dictation: true, reading: true, gpu: "", setup: { state: "done", tail: [] }, ...over });
const CMDS = ["voice-setup", "voice-state", "voice-remove", "switch-set"] as const;

test("rowActions : la voix installée offre « Désinstaller la voix », avec une confirmation qui nomme le dossier et plusieurs Go", () => {
  const a = rowActions(voix({ voice: installed() }), CMDS);
  assert.equal(a.remove?.label, "Désinstaller la voix");
  assert.match(a.remove?.confirm ?? "", /\/data\/voice/);
  assert.match(a.remove?.confirm ?? "", /plusieurs Go/);
  assert.deepEqual(a.voice, { enabled: false, label: "Couper la voix" });   // la désinstallation s'ajoute à la coupure
});

test("rowActions : la dictée seule ou la lecture seule suffit à offrir la désinstallation, voix coupée comprise", () => {
  assert.ok(rowActions(voix({ voice: installed({ reading: false }) }), CMDS).remove);
  assert.ok(rowActions(voix({ voice: installed({ dictation: false }) }), CMDS).remove);
  assert.ok(rowActions(voix({ on: false, cut: "flag", voice: installed() }), CMDS).remove);
});

test("rowActions : rien d'installé, installation en cours, ou pas de voice-remove : pas de désinstallation", () => {
  assert.equal(rowActions(voix({ voice: installed({ dictation: false, reading: false }) }), CMDS).remove, undefined);
  assert.equal(rowActions(voix({ voice: installed({ setup: { state: "running", tail: [] } }) }), CMDS).remove, undefined);
  assert.equal(rowActions(voix({ voice: installed() }), ["voice-setup", "voice-state"]).remove, undefined);
  assert.equal(rowActions(voix(), CMDS).remove, undefined);   // la passerelle n'a rien dit de l'installation
  assert.equal(rowActions(discord(), CMDS).remove, undefined);
});

const voice = (setup: VoiceExtView["setup"], dictation = false, reading = false): VoiceExtView => ({ dir: "/v", dictation, reading, gpu: "", setup });

test("setupShown : l'encart de l'installation suit l'état, sauf « terminée » quand plus rien n'est installé (après une désinstallation)", () => {
  assert.equal(setupShown(voice({ state: "idle", tail: [] })), false);
  assert.equal(setupShown(voice({ state: "running", tail: ["x"] })), true);
  assert.equal(setupShown(voice({ state: "failed", tail: ["x"] })), true);
  assert.equal(setupShown(voice({ state: "done", tail: ["x"] }, true, true)), true);
  assert.equal(setupShown(voice({ state: "done", tail: ["x"] }, false, true)), true);
  assert.equal(setupShown(voice({ state: "done", tail: ["x"] }, true, false)), true);
  assert.equal(setupShown(voice({ state: "done", tail: ["x"] })), false);
});
