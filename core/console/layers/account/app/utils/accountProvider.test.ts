// What a provider's section says of itself, from what is known of it: its phase, its pill, its three steps (pure).
import { test } from "node:test";
import assert from "node:assert/strict";
import { isKeyAccount, providerIdentity, providerPhase, providerPill, providerSteps, providerWords, type ProviderKnown } from "./accountProvider.ts";
import { tongueOf } from "../../../../test/i18n.ts";

const FR = tongueOf("fr");
const known = (o: Partial<ProviderKnown> = {}): ProviderKnown =>
  ({ loggedIn: true, login: false, starting: false, urlFailed: false, sending: false, codeFailed: false, verifying: "idle", differs: false, ...o });

const PHASES: [string, Partial<ProviderKnown>, string][] = [
  ["out", { loggedIn: false }, "out"],
  ["a login started, waiting", { loggedIn: false, login: true }, "step1"],
  ["the address did not come", { loggedIn: false, urlFailed: true }, "failUrl"],
  ["the code is sent", { loggedIn: false, login: true, sending: true }, "sending"],
  ["the code is refused", { loggedIn: false, login: true, codeFailed: true }, "failCode"],
  ["connected, the probe reads", { verifying: "running" }, "checking"],
  ["connected, the probe failed", { verifying: "failed" }, "failCheck"],
  ["connected", {}, "in"],
  ["connected to another account", { differs: true }, "differs"],
];
for (const [name, o, phase] of PHASES) test(`463:C6 phase: ${name} is ${phase}`, () => assert.equal(providerPhase(known(o)), phase));

test("463:C7 the pill of each phase: its tone, its words", () => {
  const pill = (phase: Parameters<typeof providerPill>[0]) => { const p = providerPill(phase, FR); return [p.tone, p.text]; };
  assert.deepEqual(pill("out"), ["bad", "Non connecté"]);
  assert.deepEqual(pill("failUrl"), ["bad", "Non connecté"]);
  assert.deepEqual(pill("failCode"), ["bad", "Non connecté"]);
  assert.deepEqual(pill("step1"), ["active", "Connexion…"]);
  assert.deepEqual(pill("sending"), ["active", "Connexion…"]);
  assert.deepEqual(pill("checking"), ["active", "Vérification…"]);
  assert.deepEqual(pill("failCheck"), ["warn", "Connecté, non vérifié"]);
  assert.deepEqual(pill("differs"), ["warn", "Autre compte"]);
  assert.deepEqual(pill("in"), ["ok", "Connecté"]);
});

test("463:C7 the steps: the one under way, the ones done, the one that failed", () => {
  const steps = (phase: Parameters<typeof providerSteps>[0], starting = false) => providerSteps(phase, starting);
  assert.deepEqual(steps("out"), ["wait", "wait", "wait"]);
  assert.deepEqual(steps("out", true), ["busy", "wait", "wait"]);
  assert.deepEqual(steps("step1"), ["current", "wait", "wait"]);
  assert.deepEqual(steps("failUrl"), ["failed", "wait", "wait"]);
  assert.deepEqual(steps("sending"), ["done", "busy", "wait"]);
  assert.deepEqual(steps("failCode"), ["done", "failed", "wait"]);
  assert.deepEqual(steps("checking"), ["done", "done", "busy"]);
  assert.deepEqual(steps("failCheck"), ["done", "done", "failed"]);
  assert.deepEqual(steps("in"), ["done", "done", "done"]);
});

test("the pills say their words in English", () => {
  const en = tongueOf("en");
  assert.equal(providerPill("out", en).text, "Not connected");
  assert.equal(providerPill("failCheck", en).text, "Connected, not checked");
  assert.equal(providerPill("checking", en).text, "Checking…");
});

test("463:C6 a key account is told by its key's end, not by the harness's name; Non connecté is neutral for it", () => {
  const claude = { harness: "claude", logged_in: true, setup: false } as never;
  const vibe = { harness: "vibe", logged_in: false, hint: "", source: "" } as never;
  assert.equal(isKeyAccount(claude), false);
  assert.equal(isKeyAccount(vibe), true);
  assert.equal(isKeyAccount(null), false);
  assert.notEqual(providerWords(vibe), providerWords(claude));
  assert.equal(providerPill("out", FR, "neutral").tone, "neutral");
});

test("463:C6 each harness has its name, its mark and its own read key, Claude Code's being the header's", () => {
  assert.deepEqual([providerIdentity("claude").mark, providerIdentity("claude").read], ["claude", "account"]);
  assert.deepEqual([providerIdentity("vibe").mark, providerIdentity("vibe").read], ["mistral", "account-vibe"]);
});
