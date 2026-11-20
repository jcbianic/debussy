import { test } from "node:test";
import assert from "node:assert/strict";
import {
  accountExpectedSaid, accountFacts, accountVerdict, quotaHistoryStatus, quotaLabel, accountTone, quotaPace, quotaPct, quotaResets, quotaSeen, quotaSeries,
  quotaShort, type Account, type AccountQuotaHistory, type AccountQuotaWindow,
} from "./account.ts";

const NONE = { email: "", seen: "", seen_at: null, differs: false };
const OTHER = { email: "jean@example.org", seen: "marie@example.org", seen_at: "2026-11-09T09:00:00Z", differs: true };
const account = (o: Partial<Account>): Account =>
  ({ logged_in: true, method: "claude.ai", provider: "firstParty", email: "", organization: "", plan: "", expires_at: "", login: null, expected: NONE, ...o });

test("the verdict says who is logged in, or that no one is, and warns of another account than the expected one", () => {
  assert.deepEqual(accountVerdict(account({ email: "jean@example.org" })), { tone: "ok", text: "Connecté : jean@example.org" });
  assert.deepEqual(accountVerdict(account({})), { tone: "ok", text: "Connecté" });
  assert.equal(accountVerdict(account({ logged_in: false })).tone, "bad");
  assert.deepEqual(accountVerdict(account({ email: "marie@example.org", expected: OTHER })),
    { tone: "warn", text: "Connecté : marie@example.org, attendu : jean@example.org" });
});

test("the warning names both accounts, and says nothing when they do not differ", () => {
  assert.equal(accountExpectedSaid(OTHER),
    "Claude Code est connecté à marie@example.org, mais cette instance attend jean@example.org : les sessions consomment le quota de marie@example.org.");
  assert.equal(accountExpectedSaid({ ...OTHER, seen: "jean@example.org", differs: false }), "");
});

test("the facts name the plan and the provider, and leave out what Claude Code does not say", () => {
  const facts = accountFacts(account({ email: "jean@example.org", plan: "max", organization: "Atelier" }));
  assert.deepEqual(facts.map((f) => [f.label, f.value]), [
    ["Email", "jean@example.org"], ["Organisation", "Atelier"], ["Offre", "Claude Max"], ["Fournisseur", "Anthropic"], ["Méthode", "claude.ai"],
  ]);
  const raw = accountFacts(account({ plan: "galactic", provider: "elsewhere", method: "", expires_at: "2027-01-01" }));
  assert.deepEqual(raw.map((f) => f.value), ["galactic", "elsewhere", "2027-01-01"]);
});

const win = (o: Partial<AccountQuotaWindow>): AccountQuotaWindow => ({ kind: "seven_day", used: 0.5, resets_at: "", status: "allowed", reset: false, level: "ok", target: null, pace: "unknown", ...o });
const NOW = Date.parse("2026-11-09T10:00:00Z");

test("a window is named short and in words, its share and its level", () => {
  assert.deepEqual([quotaShort(win({})), quotaLabel(win({ kind: "five_hour" })), quotaShort(win({ kind: "other" }))], ["7 j", "5 heures", "other"]);
  assert.equal(quotaPct(win({ used: 0.766 })), "77 %");
  assert.equal(quotaPct(win({ reset: true })), "—");
});

test("a level, a window's or the quota's, is the tone of its name", () => {
  assert.deepEqual((["ok", "warn", "bad", "neutral"] as const).map(accountTone), ["ok", "warn", "bad", "neutral"]);
});

test("who read it and when, and when a window starts again", () => {
  const reading = { seen_at: "2026-11-09T09:48:00Z", windows: [], source: "run" as const, session_name: "alpha" };
  const q = { level: "ok" as const, fresh: true, probed_at: null, problem: "", expected: NONE };
  assert.equal(quotaSeen({ ...q, reading }, NOW), "lu il y a 12 min par la session alpha");
  assert.equal(quotaSeen({ ...q, reading: { ...reading, source: "probe" }, fresh: false }, NOW), "lu il y a 12 min par la sonde (périmé)");
  assert.match(quotaSeen({ ...q, reading: null, fresh: false }, NOW), /^jamais lu/);
  assert.equal(quotaResets(win({ resets_at: "2026-11-09T14:00:00Z" }), NOW, "UTC"), "repart dans 4 h");
  assert.equal(quotaResets(win({ resets_at: "2026-11-09T10:20:00Z" }), NOW, "UTC"), "repart dans 20 min");
  assert.equal(quotaResets(win({ resets_at: "2026-11-12T08:00:00Z" }), NOW, "UTC"), "repart le 12/11 08:00 (UTC)");
  assert.equal(quotaResets(win({ resets_at: "2026-11-09T09:00:00Z" }), NOW, "UTC"), "est reparti");
  assert.equal(quotaResets(win({}), NOW, "UTC"), "—");
  assert.equal(quotaResets(win({ resets_at: "2026-11-12T08:00:00Z" }), NOW, "Europe/Paris"), "repart le 12/11 09:00 (UTC)");
});

const history = (o: Partial<AccountQuotaHistory>): AccountQuotaHistory =>
  ({ period: "24h", step: 300, start: "2026-11-08T12:00:00Z", end: "2026-11-09T12:00:00Z", since: null, series: [], ...o });

test("the history draws a line per window, in %, broken where the window started again", () => {
  const h = history({ since: "2026-11-09T08:00:00Z", series: [
    { kind: "five_hour", points: [
      { at: "2026-11-09T08:00:00Z", used: 0.2, restarted: false }, { at: "2026-11-09T09:00:00Z", used: 0.555, restarted: false },
      { at: "2026-11-09T11:00:00Z", used: 0.05, restarted: true },
    ] },
    { kind: "seven_day_galactic", points: [{ at: "2026-11-09T08:00:00Z", used: 0.4, restarted: false }] },
  ] });
  const [five, other] = quotaSeries(h);
  assert.deepEqual([five!.key, five!.label, other!.label], ["five_hour", "5 heures", "seven_day_galactic"]);
  assert.deepEqual(five!.pieces.map((piece) => piece.map((p) => p.v)), [[20, 55.5], [5]]);
  assert.equal(five!.pieces[0]![0]!.t, Date.parse("2026-11-09T08:00:00Z"));
});

test("the history says its step and since when, or that it holds nothing yet", () => {
  assert.match(quotaHistoryStatus(history({}), "UTC"), /^Pas encore de relevé/);
  const h = history({ period: "7d", step: 1800, since: "2026-11-09T08:12:00Z", series: [{ kind: "seven_day", points: [] }] });
  assert.equal(quotaHistoryStatus(h, "UTC"), "Au plus un point toutes les 30 min, depuis le 9 nov., 08:12 (UTC).");
  assert.equal(quotaHistoryStatus(h, "Europe/Paris"), "Au plus un point toutes les 30 min, depuis le 9 nov., 09:12 (UTC).");
  assert.match(quotaHistoryStatus({ ...h, step: 3600 }, "UTC"), /toutes les heures/);
});

test("a window is said against its target, and nothing without one", () => {
  assert.equal(quotaPace(win({ target: 0.5, pace: "above" })), "au-dessus de la cible (cible 50 %)");
  assert.equal(quotaPace(win({ target: 0.5, pace: "below" })), "en dessous de la cible (cible 50 %)");
  assert.equal(quotaPace(win({ target: 0.5, pace: "on" })), "dans la cible (cible 50 %)");
  assert.equal(quotaPace(win({})), "");
});
