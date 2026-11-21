// What the account's utils write, in the reader's language: French is the reference (account.test.ts), English is here.
import { test } from "node:test";
import assert from "node:assert/strict";
import { tongueOf } from "../../../../test/i18n.ts";
import { accountExpectedSaid, accountFacts, accountVerdict, quotaHistoryStatus, quotaLabel, quotaPace, quotaResets, quotaSeen, quotaShort, QUOTA_PERIODS } from "./account.ts";

const fr = tongueOf("fr");
const en = tongueOf("en");
const win = (over: object = {}) => ({ kind: "seven_day", used: 0.77, resets_at: "", status: "allowed", reset: false, level: "ok", target: 0.5, pace: "above", ...over }) as never;
const NOW = Date.parse("2026-11-09T09:00:00Z");

test("the account's verdict, its warning and its facts are said in English, and in French", () => {
  const account = (over: object = {}) => ({ logged_in: true, email: "jean@example.org", organization: "Acme", plan: "max", provider: "firstParty", method: "oauth", expires_at: "", expected: { email: "", seen: "", seen_at: null, differs: false }, login: null, ...over }) as never;
  assert.equal(accountVerdict(account({ logged_in: false }), en).text, "Not connected");
  assert.equal(accountVerdict(account(), en).text, "Connected: jean@example.org");
  assert.equal(accountVerdict(account({ expected: { email: "a@x.org", seen: "b@x.org", differs: true } }), en).text, "Connected: jean@example.org, expected: a@x.org");
  assert.equal(accountVerdict(account(), fr).text, "Connecté : jean@example.org");
  assert.equal(accountExpectedSaid({ email: "a@x.org", seen: "b@x.org", seen_at: null, differs: true }, en), "Claude Code is connected to b@x.org, but this instance expects a@x.org: the sessions use up b@x.org's quota.");
  assert.deepEqual(accountFacts(account(), en).map((f) => f.label), ["Email", "Organization", "Plan", "Provider", "Method"]);
});

test("a quota window, its pace, who read it and when it starts again are said in English, and in French", () => {
  assert.equal(quotaShort(win(), en), "7 d");
  assert.equal(quotaShort(win(), fr), "7 j");
  assert.equal(quotaLabel(win({ kind: "seven_day_opus" }), en), "7 days, Opus");
  assert.equal(quotaLabel(win({ kind: "other" }), en), "other");
  assert.equal(quotaPace(win(), en), "above target (target 50 %)");
  assert.equal(quotaPace(win({ pace: "below" }), fr), "en dessous de la cible (cible 50 %)");
  assert.equal(quotaPace(win({ pace: "on" }), en), "on target (target 50 %)");
  const quota = (over: object = {}) => ({ reading: { seen_at: "2026-11-09T08:48:00Z", windows: [], source: "run", session_name: "alpha" }, level: "ok", fresh: true, probed_at: null, problem: "", expected: {}, ...over }) as never;
  assert.equal(quotaSeen(quota(), NOW, en), "read 12 min ago by session alpha");
  assert.equal(quotaSeen(quota({ fresh: false }), NOW, en), "read 12 min ago by session alpha (stale)");
  assert.equal(quotaSeen(quota({ reading: null }), NOW, en), "never read: no session has run, and the probe has said nothing");
  const resets = (at: string) => quotaResets(win({ resets_at: at }), NOW, "UTC", en);
  assert.equal(resets("2026-11-09T08:00:00Z"), "has started again");
  assert.equal(resets("2026-11-09T09:30:00Z"), "starts again in 30 min");
  assert.equal(resets("2026-11-09T13:00:00Z"), "starts again in 4 h");
  assert.equal(quotaResets(win({ resets_at: "2026-11-09T13:00:00Z" }), NOW, "UTC", fr), "repart dans 4 h");
  assert.deepEqual(QUOTA_PERIODS.map((p) => en.label(p.label)), ["24 h", "7 d", "30 d"]);
  assert.equal(quotaHistoryStatus({ series: [], since: null, step: 300 } as never, "UTC", en), "No reading yet: each running session reads the quota, and the probe does when it is looked at.");
  assert.match(quotaHistoryStatus({ series: [{}], since: "2026-11-09T08:00:00Z", step: 3600 } as never, "UTC", en), /^At most one point every hour, since /);
});
