import { test } from "node:test";
import assert from "node:assert/strict";
import { tongueOf } from "../../../../test/i18n.ts";
import {
  extensionState, extensionSuggestions, extensionWhy, instanceActButton, instanceDefinitionFacts, instanceEngine, instanceExtensionsRestart, instanceExtensionsSaid,
  instanceHint, instanceLastRestart, instanceRefusal, instanceShortcutsSaid, instanceTransitionSteps, instanceTransitionTitle, stewardSaid, stewardText, updateLag, updatePill, updateVerdict,
} from "./instance.ts";

const fr = tongueOf("fr");
const en = tongueOf("en");
const check = (over: object = {}) => ({ by: "tag", running: "0.2.0", latest: "0.2.2", behind: ["0.2.1", "0.2.2"], up_to_date: false, channel: "stable", source: "pypi", checked_at: "", ...over }) as never;
const ago = (iso: string) => `<${iso}>`;

test("what a check says is said in English, with their plurals", () => {
  assert.equal(updateLag(check(), en), "2 versions");
  assert.equal(updateLag(check({ behind: ["0.2.1"] }), en), "1 version");
  assert.equal(updateVerdict(check({ latest: null }), en).text, "No version of Debussy is published yet.");
  assert.equal(updateVerdict(check(), en).text, "2 versions behind: 0.2.1, 0.2.2.");
  assert.equal(updateVerdict(check({ channel: "nightly", up_to_date: true, behind: [] }), en).text, "Up to date (latest version, nightlies included: 0.2.2).");
  assert.equal(updatePill(check(), en), "Debussy 0.2.2 available");
  assert.equal(instanceHint({ debussy: "0.2.0" } as never, check(), en), "2 versions of Debussy behind");
  assert.equal(instanceEngine({ checkout: null, pinned: "0.2.0" } as never, en), "installed, pinned to v0.2.0");
});

test("the last restart or update, its steps and its title are said in English, and in French", () => {
  const phase = (over: object = {}) => ({ state: "done", kind: "update", asked_at: "A", done_at: "D", target: "0.2.2", stage: "", why: "", debussy: "0.2.2", pin: "", ...over }) as never;
  assert.equal(instanceLastRestart(phase({ state: "going", done_at: "", stage: "switching" }), ago, en)!.text, "Update to 0.2.2 under way (switching), asked <A>");
  assert.equal(instanceLastRestart(phase({ state: "going", done_at: "", stage: "switching" }), ago, fr)!.text, "Mise à jour vers 0.2.2 en cours (bascule), demandée <A>");
  assert.equal(instanceLastRestart(phase({ kind: "restart", state: "failed", why: "boom" }), ago, en)!.text, "Restart failed <D>: boom");
  assert.equal(instanceLastRestart(phase({ kind: "restart" }), ago, en)!.text, "Restarted <D>");
  assert.equal(instanceLastRestart(phase({ pin: "denied" }), ago, en)!.text, "Updated <D>, Debussy 0.2.2; the pin was not pushed: denied");
  assert.deepEqual(instanceTransitionSteps({ kind: "restart", phase: "going" }, null, en).map((s) => s.label), ["Asked", "Stopping and restarting the gateway and the console", "Back"]);
  const upd = (over: object = {}) => ({ step: "preparing", target: "0.2.2", running: "0.2.1", asked_at: "A", pr: "", url: "", others: 0, reason: "", why: "", held: false, ...over }) as never;
  assert.deepEqual(instanceTransitionSteps({ kind: "update", phase: "going" }, upd({ target: "" }), en).map((s) => s.label),
    ["Preparation: git pull, uv sync, console alongside", "Ready", "Switching to the new code", "Done"]);
  assert.deepEqual(instanceTransitionSteps({ kind: "update", phase: "going" }, upd(), fr).map((s) => s.label),
    ["Publication", "Alignement", "Préparation : paquets, console à côté", "Prête", "Bascule sur le nouveau code", "Réussie"]);
  assert.equal(instanceTransitionTitle({ kind: "update", phase: "going" }, upd(), en), "Updating Debussy to 0.2.2");
  assert.equal(instanceTransitionTitle({ kind: "update", phase: "back" }, upd({ reason: "failed" }), en), "The update to 0.2.2 did not get through: Debussy still runs 0.2.1");
  assert.equal(instanceTransitionTitle({ kind: "update", phase: "going" }, upd({ held: true }), fr), "Mise à jour vers 0.2.2 suspendue");
});

test("the acts, the extensions, the shortcuts and the steward's pill are said in English, and in French", () => {
  assert.deepEqual(instanceActButton("update", en), { label: "Update Debussy", icon: "i-lucide-download", confirm: "Confirm the update and the restart" });
  assert.equal(instanceActButton("restart", fr)!.label, "Redémarrer pour l'appliquer");
  assert.deepEqual(extensionState({ state: "failed" }, en), { label: "failed", tone: "bad" });
  assert.equal(extensionWhy({ state: "off", why: "" } as never, en), "Off in debussy.toml (enabled = false).");
  assert.deepEqual(extensionSuggestions(null, en), ["Which extensions exist?", "Install an extension"]);
  assert.equal(instanceExtensionsSaid([], en), "none declared");
  assert.equal(instanceExtensionsSaid([{ state: "loaded" }, { state: "off" }] as never, en), "2 declared · 1 loaded");
  assert.equal(instanceExtensionsSaid([{ state: "loaded" }] as never, fr), "1 déclarée · 1 chargée");
  assert.equal(instanceExtensionsSaid([{ state: "off" }, { state: "off" }] as never, fr), "2 déclarées · 0 chargée");
  assert.equal(instanceExtensionsRestart({ changed: true, changes: [] }, en), "the changes of debussy.toml");
  assert.equal(instanceShortcutsSaid({ chosen: { a: ["x"] }, problem: "" } as never, en), "1 command with keys chosen by the instance");
  assert.equal(instanceShortcutsSaid({ chosen: {}, problem: "" } as never, en), "The console's keys: the instance chooses none");
  assert.equal(stewardText([], en), "no conversation yet");
  assert.equal(stewardSaid({ id: "a1", name: "Satie", title: "Instance Steward" }, [], en), "Satie (Instance Steward): no conversation yet");
  assert.equal(stewardText([{ status: "running", pending: 2 }] as never, en), "1 running · 2 waiting");
  assert.equal(stewardText([{ status: "done", pending: 0 }] as never, en), "at rest");
  assert.deepEqual(instanceDefinitionFacts({ name: "N", id: "i", version: "v", ports: { gateway: 1, console: 2 } } as never, [], en).map((f) => f.label), ["Name", "Id", "Version", "Product", "Icon", "Ports (debussy.toml)"]);
});

test("567:C1 the refusal of a click is said in English, per act", () => {
  const no = { data: { code: "NO_TAKER" } };
  assert.match(instanceRefusal(no, "update", en)!, /^Update refused: nothing takes requests\. .* Nothing was written\.$/);
  assert.match(instanceRefusal(no, "restart", en)!, /^Restart refused: nothing takes requests\. .* Nothing was written\.$/);
  assert.match(instanceRefusal(no, "publish", en)!, /^Publication refused: nothing takes requests\. .* The draft is kept\.$/);
});
