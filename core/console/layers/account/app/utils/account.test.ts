import { test } from "node:test";
import assert from "node:assert/strict";
import { accountFacts, accountVerdict, quotaLabel, quotaLevel, quotaPct, quotaResets, quotaSeen, quotaShort, quotaTone, type Account, type AccountQuota, type AccountQuotaWindow } from "./account.ts";

const account = (o: Partial<Account>): Account =>
  ({ logged_in: true, method: "claude.ai", provider: "firstParty", email: "", organization: "", plan: "", expires_at: "", login: null, ...o });

test("the verdict says who is logged in, or that no one is", () => {
  assert.deepEqual(accountVerdict(account({ email: "jean@example.org" })), { tone: "ok", text: "Connecté : jean@example.org" });
  assert.deepEqual(accountVerdict(account({})), { tone: "ok", text: "Connecté" });
  assert.equal(accountVerdict(account({ logged_in: false })).tone, "bad");
});

test("the facts name the plan and the provider, and leave out what Claude Code does not say", () => {
  const facts = accountFacts(account({ email: "jean@example.org", plan: "max", organization: "Atelier" }));
  assert.deepEqual(facts.map((f) => [f.label, f.value]), [
    ["Email", "jean@example.org"], ["Organisation", "Atelier"], ["Offre", "Claude Max"], ["Fournisseur", "Anthropic"], ["Méthode", "claude.ai"],
  ]);
  const raw = accountFacts(account({ plan: "galactic", provider: "elsewhere", method: "", expires_at: "2027-01-01" }));
  assert.deepEqual(raw.map((f) => f.value), ["galactic", "elsewhere", "2027-01-01"]);
});

const win = (o: Partial<AccountQuotaWindow>): AccountQuotaWindow => ({ kind: "seven_day", used: 0.5, resets_at: "", status: "allowed", reset: false, ...o });
const NOW = Date.parse("2026-11-09T10:00:00Z");

test("a window is named short and in words, its share and its level", () => {
  assert.deepEqual([quotaShort(win({})), quotaLabel(win({ kind: "five_hour" })), quotaShort(win({ kind: "other" }))], ["7 j", "5 heures", "other"]);
  assert.equal(quotaPct(win({ used: 0.766 })), "77 %");
  assert.equal(quotaPct(win({ reset: true })), "—");
  assert.deepEqual([0.5, 0.75, 0.9].map((used) => quotaTone(win({ used }))), ["ok", "warn", "bad"]);
  assert.equal(quotaTone(win({ status: "allowed_warning", used: 0.1 })), "warn");
  assert.equal(quotaTone(win({ status: "rejected", used: 0.1 })), "bad");
  assert.equal(quotaTone(win({ used: 0.99, reset: true })), "neutral");
});

test("the quota's level is its worst window's", () => {
  const q = (windows: AccountQuotaWindow[]): AccountQuota => ({ reading: { seen_at: "x", windows, source: "probe", session_name: "" }, fresh: true, probed_at: null, problem: "" });
  assert.equal(quotaLevel(q([win({ used: 0.2 }), win({ kind: "five_hour", used: 0.8 })])), "warn");
  assert.equal(quotaLevel(q([])), "neutral");
  assert.equal(quotaLevel(null), "neutral");
});

test("who read it and when, and when a window starts again", () => {
  const reading = { seen_at: "2026-11-09T09:48:00Z", windows: [], source: "run" as const, session_name: "alpha" };
  assert.equal(quotaSeen({ reading, fresh: true, probed_at: null, problem: "" }, NOW), "lu il y a 12 min par la session alpha");
  assert.equal(quotaSeen({ reading: { ...reading, source: "probe" }, fresh: false, probed_at: null, problem: "" }, NOW), "lu il y a 12 min par la sonde (périmé)");
  assert.match(quotaSeen({ reading: null, fresh: false, probed_at: null, problem: "" }, NOW), /^jamais lu/);
  assert.equal(quotaResets(win({ resets_at: "2026-11-09T14:00:00Z" }), NOW), "repart dans 4 h");
  assert.equal(quotaResets(win({ resets_at: "2026-11-09T10:20:00Z" }), NOW), "repart dans 20 min");
  assert.equal(quotaResets(win({ resets_at: "2026-11-12T08:00:00Z" }), NOW), "repart le 12/11 08:00 (UTC)");
  assert.equal(quotaResets(win({ resets_at: "2026-11-09T09:00:00Z" }), NOW), "est reparti");
  assert.equal(quotaResets(win({}), NOW), "—");
});
