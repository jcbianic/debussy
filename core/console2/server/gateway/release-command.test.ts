import assert from "node:assert/strict";
import { test } from "node:test";
import { ContractError } from "../../contract/contract.ts";
import { RELEASE_COMMAND_KINDS, isReleaseCommandKind, parseReleaseCommand } from "../../contract-guildery/releases.ts";

const bad = (raw: unknown, field?: string) =>
  assert.throws(() => parseReleaseCommand(raw), (e: unknown) => e instanceof ContractError && (field === undefined || e.field === field));

test("chaque kind de release est reconnu, les autres non", () => {
  for (const k of RELEASE_COMMAND_KINDS) assert.equal(isReleaseCommandKind(k), true);
  for (const k of ["verdict", "close", "problem", "", undefined, 3, "ship-merge2"]) assert.equal(isReleaseCommandKind(k), false);
  bad({ kind: "verdict", task: "x" }, "kind");
  bad("ship-merge");
  bad(null);
});

test("release-plan-order : une liste d'identifiants sans doublon", () => {
  assert.deepEqual(parseReleaseCommand({ kind: "release-plan-order", ids: ["1.7.0", "p-1-ab"] }), { kind: "release-plan-order", ids: ["1.7.0", "p-1-ab"] });
  bad({ kind: "release-plan-order", ids: ["a", "a"] }, "ids");
  bad({ kind: "release-plan-order", ids: [3] }, "ids");
  bad({ kind: "release-plan-order", ids: ["a"], extra: 1 }, "extra");
});

test("release-plan-add : nature, titre non vide et borné, direction facultative", () => {
  assert.deepEqual(parseReleaseCommand({ kind: "release-plan-add", type: "minor", title: " Le plan " }), { kind: "release-plan-add", type: "minor", title: "Le plan" });
  assert.deepEqual(parseReleaseCommand({ kind: "release-plan-add", type: "patch", title: "t", direction: "d" }), { kind: "release-plan-add", type: "patch", title: "t", direction: "d" });
  bad({ kind: "release-plan-add", type: "huge", title: "t" }, "type");
  bad({ kind: "release-plan-add", type: "patch", title: "  " }, "title");
  bad({ kind: "release-plan-add", type: "patch", title: "x".repeat(201) }, "title");
});

test("release-plan-budget et release-direction", () => {
  assert.deepEqual(parseReleaseCommand({ kind: "release-plan-budget", id: "1.7.0", usd: 40 }), { kind: "release-plan-budget", id: "1.7.0", usd: 40 });
  bad({ kind: "release-plan-budget", id: "1.7.0" }, "usd");
  bad({ kind: "release-plan-budget", id: "1.7.0", usd: -1 }, "usd");
  assert.deepEqual(parseReleaseCommand({ kind: "release-direction", id: "1.7.0", text: "" }), { kind: "release-direction", id: "1.7.0", text: "" });
  bad({ kind: "release-direction", id: "1.7.0" }, "text");
  bad({ kind: "release-direction", id: "../x", text: "t" }, "id");
});

test("release-new : nom provisoire de la v1, issues bornées", () => {
  assert.deepEqual(parseReleaseCommand({ kind: "release-new", version: "mineure-plan", text: "t", issues: [3, 4] }), { kind: "release-new", version: "mineure-plan", text: "t", issues: [3, 4] });
  bad({ kind: "release-new", version: "1.7.0", text: "t" }, "version");
  bad({ kind: "release-new", version: "patch-x", text: "t" }, "version");
  bad({ kind: "release-new", version: "patch-ok", text: "" }, "text");
  bad({ kind: "release-new", version: "patch-ok", text: "t", issues: Array.from({ length: 13 }, (_, i) => i + 1) }, "issues");
});

test("grill-answer et grill-visual : la clé d'option est gardée telle quelle", () => {
  assert.deepEqual(parseReleaseCommand({ kind: "grill-answer", id: "1.6.0", question: "q1", key: "B", note: "n" }), { kind: "grill-answer", id: "1.6.0", question: "q1", key: "B", note: "n" });
  for (const key of ["agree", "other", "no", "dig", "later"]) parseReleaseCommand({ kind: "grill-answer", id: "1.6.0", question: "q1", key });
  bad({ kind: "grill-answer", id: "1.6.0", question: "q1", key: "a b" }, "key");
  bad({ kind: "grill-answer", id: "1.6.0", question: "", key: "A" }, "question");
  bad({ kind: "grill-answer", id: "1.6.0", question: "q1", key: "A", note: "x".repeat(3001) }, "note");
  assert.deepEqual(parseReleaseCommand({ kind: "grill-visual", id: "1.6.0", question: "q1" }), { kind: "grill-visual", id: "1.6.0", question: "q1" });
});

test("review-answer : les cinq choix, `issue` et `follow-up` acceptés", () => {
  for (const verdict of ["fix", "issue", "follow-up", "accept", "dig"]) assert.equal(parseReleaseCommand({ kind: "review-answer", id: "1.6.0", finding: "f1", verdict }).kind, "review-answer");
  bad({ kind: "review-answer", id: "1.6.0", finding: "f1", verdict: "later" }, "verdict");
  bad({ kind: "review-answer", id: "1.6.0", finding: "f1" }, "verdict");
});

test("ship-merge : la tête vue par le Directeur est obligatoire", () => {
  assert.deepEqual(parseReleaseCommand({ kind: "ship-merge", id: "1.6.0", head: "abc1234" }), { kind: "ship-merge", id: "1.6.0", head: "abc1234" });
  bad({ kind: "ship-merge", id: "1.6.0" }, "head");
  bad({ kind: "ship-merge", id: "1.6.0", head: "main" }, "head");
});

test("pr-verdict : un numéro de PR, un des cinq verdicts, la ligne de preuve seulement pour une preuve", () => {
  assert.deepEqual(parseReleaseCommand({ kind: "pr-verdict", id: "1.6.0", pr: 12, verdict: "approve" }), { kind: "pr-verdict", id: "1.6.0", pr: 12, verdict: "approve" });
  assert.deepEqual(parseReleaseCommand({ kind: "pr-verdict", id: "1.6.0", pr: 12, verdict: "changes", note: "reprends" }), { kind: "pr-verdict", id: "1.6.0", pr: 12, verdict: "changes", note: "reprends" });
  assert.equal(parseReleaseCommand({ kind: "pr-verdict", id: "1.6.0", pr: 12, verdict: "proof", proof: "preuve: tests-verts" }).kind, "pr-verdict");
  bad({ kind: "pr-verdict", id: "1.6.0", pr: "12", verdict: "approve" }, "pr");
  bad({ kind: "pr-verdict", id: "1.6.0", pr: 0, verdict: "approve" }, "pr");
  bad({ kind: "pr-verdict", id: "1.6.0", pr: 12, verdict: "later" }, "verdict");
  bad({ kind: "pr-verdict", id: "1.6.0", pr: 12, verdict: "proof" }, "proof");
  bad({ kind: "pr-verdict", id: "1.6.0", pr: 12, verdict: "approve", proof: "preuve: x" }, "proof");
});

test("ask-answer : une clé d'ask, un choix A à D, later ou other (note requise)", () => {
  assert.deepEqual(parseReleaseCommand({ kind: "ask-answer", key: "13bd15dea3", choice: "B", note: " ok " }), { kind: "ask-answer", key: "13bd15dea3", choice: "B", note: "ok" });
  assert.deepEqual(parseReleaseCommand({ kind: "ask-answer", key: "13bd15dea3", choice: "later" }), { kind: "ask-answer", key: "13bd15dea3", choice: "later" });
  bad({ kind: "ask-answer", key: "13bd15dea3", choice: "E" }, "choice");
  bad({ kind: "ask-answer", key: "13bd15dea3", choice: "other" }, "note");
  bad({ kind: "ask-answer", key: "13bd15dea3", choice: "other", note: "  " }, "note");
  bad({ kind: "ask-answer", key: "../x", choice: "A" }, "key");
  bad({ kind: "ask-answer", key: "13bd15dea3", choice: "A", note: "x".repeat(3001) }, "note");
  bad({ kind: "ask-answer", key: "13bd15dea3", choice: "A", extra: 1 }, "extra");
});

test("ask-brief : la remarque est requise et bornée", () => {
  assert.deepEqual(parseReleaseCommand({ kind: "ask-brief", key: "13bd15dea3", note: " il manque le coût " }), { kind: "ask-brief", key: "13bd15dea3", note: "il manque le coût" });
  bad({ kind: "ask-brief", key: "13bd15dea3" }, "note");
  bad({ kind: "ask-brief", key: "13bd15dea3", note: "  " }, "note");
  bad({ kind: "ask-brief", key: "13bd15dea3", note: "x".repeat(2001) }, "note");
});

test("mail-send : un destinataire, un texte non vide de 4000 au plus, un fil facultatif", () => {
  assert.deepEqual(parseReleaseCommand({ kind: "mail-send", to: "product", text: " Salut " }), { kind: "mail-send", to: "product", text: "Salut" });
  assert.deepEqual(parseReleaseCommand({ kind: "mail-send", to: "governor", text: "t", thread: "dept-governor-20261001-101500" }), { kind: "mail-send", to: "governor", text: "t", thread: "dept-governor-20261001-101500" });
  bad({ kind: "mail-send", to: "Prod!", text: "t" }, "to");
  bad({ kind: "mail-send", to: "product", text: "  " }, "text");
  bad({ kind: "mail-send", to: "product", text: "x".repeat(4001) }, "text");
  bad({ kind: "mail-send", to: "product", text: "t", thread: "../x" }, "thread");
  bad({ kind: "mail-send", to: "product", text: "t", nope: 1 }, "nope");
});

test("switch-set : un des quatre interrupteurs, enabled booléen", () => {
  assert.deepEqual(parseReleaseCommand({ kind: "switch-set", name: "pause", enabled: false }), { kind: "switch-set", name: "pause", enabled: false });
  for (const name of ["pause", "build", "discord", "verify"]) parseReleaseCommand({ kind: "switch-set", name, enabled: true });
  bad({ kind: "switch-set", name: "improve", enabled: true }, "name");
  bad({ kind: "switch-set", name: "pause" }, "enabled");
  bad({ kind: "switch-set", name: "pause", enabled: "off" }, "enabled");
  bad({ kind: "switch-set", name: "pause", enabled: true, reason: "x" }, "reason");
});

test("line-set : une ligne de production (improve ou release:<version>), enabled booléen", () => {
  assert.deepEqual(parseReleaseCommand({ kind: "line-set", line: "improve", enabled: false }), { kind: "line-set", line: "improve", enabled: false });
  assert.deepEqual(parseReleaseCommand({ kind: "line-set", line: "improve", enabled: true }), { kind: "line-set", line: "improve", enabled: true });
  bad({ kind: "line-set", line: "pause", enabled: false }, "line");
  assert.deepEqual(parseReleaseCommand({ kind: "line-set", line: "release:1.5.2", enabled: false }), { kind: "line-set", line: "release:1.5.2", enabled: false });
  assert.deepEqual(parseReleaseCommand({ kind: "line-set", line: "release:auto-2026-10-31", enabled: true }), { kind: "line-set", line: "release:auto-2026-10-31", enabled: true });
  for (const line of ["release:", "release", "release:1.5 2", "release:../x", "release:1.5.2/x", `release:${"1".repeat(41)}`, "Release:1.5.2", "improve:1", 3, null]) bad({ kind: "line-set", line, enabled: false }, "line");
  bad({ kind: "line-set", enabled: false }, "line");
  bad({ kind: "line-set", line: "improve" }, "enabled");
  bad({ kind: "line-set", line: "improve", enabled: "off" }, "enabled");
  bad({ kind: "line-set", line: "improve", enabled: true, name: "improve" }, "name");
});

test("wake, quota-reread et gh-refresh : aucun champ", () => {
  for (const kind of ["wake", "quota-reread", "gh-refresh"]) {
    assert.deepEqual(parseReleaseCommand({ kind }), { kind });
    bad({ kind, x: 1 }, "x");
  }
});

test("budget-set : deux niveaux, échéance requise hors normal, plafond seulement pour économe", () => {
  assert.deepEqual(parseReleaseCommand({ kind: "budget-set" }), { kind: "budget-set" });
  assert.deepEqual(
    parseReleaseCommand({ kind: "budget-set", week: { mode: "burn", until: " 2026-11-02T10:00:00Z " }, fiveHour: { mode: "frugal", until: "2026-11-01T10:00:00Z", capPct: 40 }, maxWorkers: 6, note: " go " }),
    { kind: "budget-set", week: { mode: "burn", until: "2026-11-02T10:00:00Z" }, fiveHour: { mode: "frugal", until: "2026-11-01T10:00:00Z", capPct: 40 }, maxWorkers: 6, note: "go" });
  assert.deepEqual(parseReleaseCommand({ kind: "budget-set", week: { mode: "normal" } }), { kind: "budget-set", week: { mode: "normal" } });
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
  assert.deepEqual(parseReleaseCommand({ kind: "pool-set", improve: 6 }), { kind: "pool-set", improve: 6 });
  assert.deepEqual(parseReleaseCommand({ kind: "pool-set", improve: 0 }), { kind: "pool-set", improve: 0 });
  bad({ kind: "pool-set" }, "improve");
  bad({ kind: "pool-set", improve: -1 }, "improve");
  bad({ kind: "pool-set", improve: 24 }, "improve");
  bad({ kind: "pool-set", improve: 2.5 }, "improve");
  bad({ kind: "pool-set", improve: "3" }, "improve");
  bad({ kind: "pool-set", improve: 3, pool: 9 }, "pool");
});

test("services-restart : un sous-ensemble sans doublon de console2 et gateway (tick passe par Réveiller)", () => {
  assert.deepEqual(parseReleaseCommand({ kind: "services-restart", units: ["console2", "gateway"] }), { kind: "services-restart", units: ["console2", "gateway"] });
  assert.deepEqual(parseReleaseCommand({ kind: "services-restart", units: ["gateway"] }), { kind: "services-restart", units: ["gateway"] });
  bad({ kind: "services-restart" }, "units");
  bad({ kind: "services-restart", units: [] }, "units");
  assert.throws(() => parseReleaseCommand({ kind: "services-restart", units: ["tick"] }), (e: unknown) => e instanceof ContractError && e.field === "units" && e.message.includes("Réveiller"));
  bad({ kind: "services-restart", units: ["foo"] }, "units");
  bad({ kind: "services-restart", units: ["console2", "console2"] }, "units");
  bad({ kind: "services-restart", units: "console2" }, "units");
  bad({ kind: "services-restart", units: ["gateway"], now: true }, "now");
  assert.deepEqual(parseReleaseCommand({ kind: "services-restart", units: ["console2"], build: true }), { kind: "services-restart", units: ["console2"], build: true });
  bad({ kind: "services-restart", units: ["gateway"], build: true }, "build");
  bad({ kind: "services-restart", units: ["console2", "gateway"], build: true }, "build");
  bad({ kind: "services-restart", units: ["console2"], build: false }, "build");
  bad({ kind: "services-restart", units: ["console2"], build: "x" }, "build");
});
