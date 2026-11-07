import assert from "node:assert/strict";
import { test } from "node:test";
import { ContractError } from "../../contract/contract.ts";
import { EXTENSION_COMMAND_KINDS, isExtensionCommandKind, parseExtensionCommand } from "../../contract-guildery/switches.ts";

const bad = (raw: unknown, field?: string) =>
  assert.throws(() => parseExtensionCommand(raw), (e: unknown) => e instanceof ContractError && (field === undefined || e.field === field));

test("chaque kind de l'extension est reconnu, les autres non", () => {
  for (const k of EXTENSION_COMMAND_KINDS) assert.equal(isExtensionCommandKind(k), true);
  for (const k of ["verdict", "close", "problem", "", undefined, 3, "wake2", "gh-refresh", "ship-merge", "mail-send"]) assert.equal(isExtensionCommandKind(k), false);
  bad({ kind: "verdict", task: "x" }, "kind");
  bad("wake");
  bad(null);
});

test("switch-set : un des quatre interrupteurs, enabled booléen", () => {
  assert.deepEqual(parseExtensionCommand({ kind: "switch-set", name: "pause", enabled: false }), { kind: "switch-set", name: "pause", enabled: false });
  for (const name of ["pause", "build", "discord", "verify"]) parseExtensionCommand({ kind: "switch-set", name, enabled: true });
  bad({ kind: "switch-set", name: "improve", enabled: true }, "name");
  bad({ kind: "switch-set", name: "pause" }, "enabled");
  bad({ kind: "switch-set", name: "pause", enabled: "off" }, "enabled");
  bad({ kind: "switch-set", name: "pause", enabled: true, reason: "x" }, "reason");
});

test("line-set : la ligne de l'auto-amélioration, enabled booléen", () => {
  assert.deepEqual(parseExtensionCommand({ kind: "line-set", line: "improve", enabled: false }), { kind: "line-set", line: "improve", enabled: false });
  assert.deepEqual(parseExtensionCommand({ kind: "line-set", line: "improve", enabled: true }), { kind: "line-set", line: "improve", enabled: true });
  bad({ kind: "line-set", line: "pause", enabled: false }, "line");
  for (const line of ["release:1.5.2", "release", "Improve", "improve:1", 3, null]) bad({ kind: "line-set", line, enabled: false }, "line");
  bad({ kind: "line-set", enabled: false }, "line");
  bad({ kind: "line-set", line: "improve" }, "enabled");
  bad({ kind: "line-set", line: "improve", enabled: "off" }, "enabled");
  bad({ kind: "line-set", line: "improve", enabled: true, name: "improve" }, "name");
});

test("wake et quota-reread : aucun champ", () => {
  for (const kind of ["wake", "quota-reread"]) {
    assert.deepEqual(parseExtensionCommand({ kind }), { kind });
    bad({ kind, x: 1 }, "x");
  }
});

test("budget-set : deux niveaux, échéance requise hors normal, plafond seulement pour économe", () => {
  assert.deepEqual(parseExtensionCommand({ kind: "budget-set" }), { kind: "budget-set" });
  assert.deepEqual(
    parseExtensionCommand({ kind: "budget-set", week: { mode: "burn", until: " 2026-11-02T10:00:00Z " }, fiveHour: { mode: "frugal", until: "2026-11-01T10:00:00Z", capPct: 40 }, maxWorkers: 6, note: " go " }),
    { kind: "budget-set", week: { mode: "burn", until: "2026-11-02T10:00:00Z" }, fiveHour: { mode: "frugal", until: "2026-11-01T10:00:00Z", capPct: 40 }, maxWorkers: 6, note: "go" });
  assert.deepEqual(parseExtensionCommand({ kind: "budget-set", week: { mode: "normal" } }), { kind: "budget-set", week: { mode: "normal" } });
  bad({ kind: "budget-set", week: { mode: "yolo" } }, "week");
  bad({ kind: "budget-set", week: { mode: "burn" } }, "week");
  bad({ kind: "budget-set", week: "burn" }, "week");
  bad({ kind: "budget-set", week: { mode: "burn", until: "2026-11-02T10:00:00Z", capPct: 50 } }, "week");
  bad({ kind: "budget-set", fiveHour: { mode: "frugal", until: "x", capPct: 100 } }, "fiveHour");
  bad({ kind: "budget-set", fiveHour: { mode: "normal", until: "x" } }, "fiveHour");
  bad({ kind: "budget-set", week: { mode: "burn", until: "x", extra: 1 } }, "week");
  bad({ kind: "budget-set", maxWorkers: 0 }, "maxWorkers");
  bad({ kind: "budget-set", maxWorkers: 25 }, "maxWorkers");
  bad({ kind: "budget-set", note: "x".repeat(1001) }, "note");
  bad({ kind: "budget-set", other: 1 }, "other");
});

test("pool-set : les places d'auto-amélioration, un entier de 0 à 23 (la passerelle borne par le pool en vigueur)", () => {
  assert.deepEqual(parseExtensionCommand({ kind: "pool-set", improve: 6 }), { kind: "pool-set", improve: 6 });
  assert.deepEqual(parseExtensionCommand({ kind: "pool-set", improve: 0 }), { kind: "pool-set", improve: 0 });
  bad({ kind: "pool-set" }, "improve");
  bad({ kind: "pool-set", improve: -1 }, "improve");
  bad({ kind: "pool-set", improve: 24 }, "improve");
  bad({ kind: "pool-set", improve: 2.5 }, "improve");
  bad({ kind: "pool-set", improve: "3" }, "improve");
  bad({ kind: "pool-set", improve: 3, pool: 9 }, "pool");
});

test("services-restart : un sous-ensemble sans doublon de console2 et gateway (tick passe par Réveiller)", () => {
  assert.deepEqual(parseExtensionCommand({ kind: "services-restart", units: ["console2", "gateway"] }), { kind: "services-restart", units: ["console2", "gateway"] });
  assert.deepEqual(parseExtensionCommand({ kind: "services-restart", units: ["gateway"] }), { kind: "services-restart", units: ["gateway"] });
  bad({ kind: "services-restart" }, "units");
  bad({ kind: "services-restart", units: [] }, "units");
  assert.throws(() => parseExtensionCommand({ kind: "services-restart", units: ["tick"] }), (e: unknown) => e instanceof ContractError && e.field === "units" && e.message.includes("Réveiller"));
  bad({ kind: "services-restart", units: ["foo"] }, "units");
  bad({ kind: "services-restart", units: ["console2", "console2"] }, "units");
  bad({ kind: "services-restart", units: "console2" }, "units");
  bad({ kind: "services-restart", units: ["gateway"], now: true }, "now");
});
