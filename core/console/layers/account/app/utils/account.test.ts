import { test } from "node:test";
import assert from "node:assert/strict";
import {
  accountExpectedSaid, accountFacts, checkSaid, keyFacts, keyVerdict, accountVerdict, pacingFollowed, pacingState, quotaHistoryStatus, quotaLabel, accountTone, quotaPace, quotaPct, quotaResets, quotaSeen, quotaSeries,
  quotaShort, type Account, type AccountCheck, type AccountKey, type AccountQuotaHistory, type AccountQuotaWindow,
} from "./account.ts";
import { allowanceOf, quotaBeyond, quotaClosed, type AccountQuota } from "./account.ts";
import { tongueOf } from "../../../../test/i18n.ts";
const FR_TONGUE = tongueOf("fr");

const NONE = { email: "", seen: "", seen_at: null, differs: false };
const OTHER = { email: "jean@example.org", seen: "marie@example.org", seen_at: "2026-11-09T09:00:00Z", differs: true };
const account = (o: Partial<Account>): Account =>
  ({ logged_in: true, method: "claude.ai", provider: "firstParty", email: "", organization: "", plan: "", expires_at: "", login: null, expected: NONE, setup: false, ...o });

test("the verdict says who is logged in, or that no one is, and warns of another account than the expected one", () => {
  assert.deepEqual(accountVerdict(account({ email: "jean@example.org" }), FR_TONGUE), { tone: "ok", text: "Connecté : jean@example.org" });
  assert.deepEqual(accountVerdict(account({}), FR_TONGUE), { tone: "ok", text: "Connecté" });
  assert.equal(accountVerdict(account({ logged_in: false }), FR_TONGUE).tone, "bad");
  assert.deepEqual(accountVerdict(account({ email: "marie@example.org", expected: OTHER }), FR_TONGUE),
    { tone: "warn", text: "Connecté : marie@example.org, attendu : jean@example.org" });
});

test("the warning names both accounts, and says nothing when they do not differ", () => {
  assert.equal(accountExpectedSaid(OTHER, FR_TONGUE),
    "Claude Code est connecté à marie@example.org, mais cette instance attend jean@example.org : les sessions consomment le quota de marie@example.org.");
  assert.equal(accountExpectedSaid({ ...OTHER, seen: "jean@example.org", differs: false }, FR_TONGUE), "");
});

test("the facts name the plan and the provider, and leave out what Claude Code does not say", () => {
  const facts = accountFacts(account({ email: "jean@example.org", plan: "max", organization: "Atelier" }), FR_TONGUE);
  assert.deepEqual(facts.map((f) => [f.label, f.value]), [
    ["Email", "jean@example.org"], ["Organisation", "Atelier"], ["Offre", "Claude Max"], ["Fournisseur", "Anthropic"], ["Méthode", "claude.ai"],
  ]);
  const raw = accountFacts(account({ plan: "galactic", provider: "elsewhere", method: "", expires_at: "2027-01-01" }), FR_TONGUE);
  assert.deepEqual(raw.map((f) => f.value), ["galactic", "elsewhere", "2027-01-01"]);
});

const win = (o: Partial<AccountQuotaWindow>): AccountQuotaWindow => ({ kind: "seven_day", used: 0.5, resets_at: "", status: "allowed", reset: false, level: "ok", target: null, pace: "unknown", ...o });
const NOW = Date.parse("2026-11-09T10:00:00Z");

test("a window is named short and in words, its share and its level", () => {
  assert.deepEqual([quotaShort(win({}), FR_TONGUE), quotaLabel(win({ kind: "five_hour" }), FR_TONGUE), quotaShort(win({ kind: "other" }), FR_TONGUE)], ["7 j", "5 heures", "other"]);
  assert.equal(quotaPct(win({ used: 0.766 })), "77 %");
  assert.equal(quotaPct(win({ reset: true })), "—");
});

test("a level, a window's or the quota's, is the tone of its name", () => {
  assert.deepEqual((["ok", "warn", "bad", "neutral"] as const).map(accountTone), ["ok", "warn", "bad", "neutral"]);
});

test("who read it and when, and when a window starts again", () => {
  const reading = { seen_at: "2026-11-09T09:48:00Z", windows: [], source: "run" as const, session_name: "alpha" };
  const q = { level: "ok" as const, fresh: true, probed_at: null, problem: "", closed: null, expected: NONE, pacing: { mode: "burn", kind: "seven_day", set_at: null, held: "" } };
  assert.equal(quotaSeen({ ...q, reading }, NOW, FR_TONGUE), "lu il y a 12 min par la session alpha");
  assert.equal(quotaSeen({ ...q, reading: { ...reading, source: "probe" }, fresh: false }, NOW, FR_TONGUE), "lu il y a 12 min par la sonde (périmé)");
  assert.match(quotaSeen({ ...q, reading: null, fresh: false }, NOW, FR_TONGUE), /^jamais lu/);
  assert.equal(quotaResets(win({ resets_at: "2026-11-09T14:00:00Z" }), NOW, "UTC", FR_TONGUE), "repart dans 4 h");
  assert.equal(quotaResets(win({ resets_at: "2026-11-09T10:20:00Z" }), NOW, "UTC", FR_TONGUE), "repart dans 20 min");
  assert.equal(quotaResets(win({ resets_at: "2026-11-12T08:00:00Z" }), NOW, "UTC", FR_TONGUE), "repart le 12/11 08:00");
  assert.equal(quotaResets(win({ resets_at: "2026-11-09T09:00:00Z" }), NOW, "UTC", FR_TONGUE), "est reparti");
  assert.equal(quotaResets(win({}), NOW, "UTC", FR_TONGUE), "—");
  assert.equal(quotaResets(win({ resets_at: "2026-11-12T08:00:00Z" }), NOW, "Europe/Paris", FR_TONGUE), "repart le 12/11 09:00");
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
  const [five, other] = quotaSeries(h, FR_TONGUE);
  assert.deepEqual([five!.key, five!.label, other!.label], ["five_hour", "5 heures", "seven_day_galactic"]);
  assert.deepEqual(five!.pieces.map((piece) => piece.map((p) => p.v)), [[20, 55.5], [5]]);
  assert.equal(five!.pieces[0]![0]!.t, Date.parse("2026-11-09T08:00:00Z"));
});

test("the history says its step and since when, or that it holds nothing yet", () => {
  assert.match(quotaHistoryStatus(history({}), "UTC", FR_TONGUE), /^Pas encore de relevé/);
  const h = history({ period: "7d", step: 1800, since: "2026-11-09T08:12:00Z", series: [{ kind: "seven_day", points: [] }] });
  assert.equal(quotaHistoryStatus(h, "UTC", FR_TONGUE), "Au plus un point toutes les 30 min, depuis le 9 nov., 08:12.");
  assert.equal(quotaHistoryStatus(h, "Europe/Paris", FR_TONGUE), "Au plus un point toutes les 30 min, depuis le 9 nov., 09:12.");
  assert.match(quotaHistoryStatus({ ...h, step: 3600 }, "UTC", FR_TONGUE), /toutes les heures/);
});

test("a window is said against its target, and nothing without one", () => {
  assert.equal(quotaPace(win({ target: 0.5, pace: "above" }), FR_TONGUE), "au-dessus de la cible (cible 50 %)");
  assert.equal(quotaPace(win({ target: 0.5, pace: "below" }), FR_TONGUE), "en dessous de la cible (cible 50 %)");
  assert.equal(quotaPace(win({ target: 0.5, pace: "on" }), FR_TONGUE), "dans la cible (cible 50 %)");
  assert.equal(quotaPace(win({}), FR_TONGUE), "");
});

test("the pace is said: the reason it holds, within the target, nothing in burn; the window followed with its target", () => {
  const pacing = (over: object) => ({ mode: "target", kind: "seven_day", set_at: null, held: "", ...over });
  const q = (over: object) => ({ level: "ok" as const, fresh: true, probed_at: null, problem: "", closed: null, expected: NONE, reading: { seen_at: "2026-11-09T09:48:00Z", windows: [win({ target: 0.5 })], source: "run" as const, session_name: "" }, pacing: pacing(over) });
  assert.equal(pacingState(q({ mode: "burn" }), FR_TONGUE), "");
  assert.equal(pacingState(q({}), FR_TONGUE), "dans la cible : rien n'est retenu");
  assert.equal(pacingState(q({ held: "rythme dépassé" }), FR_TONGUE), "rythme dépassé");
  assert.equal(pacingFollowed(q({}), FR_TONGUE), "7 jours, cible 50 %");
  assert.equal(pacingFollowed(q({ kind: "five_hour" }), FR_TONGUE), "5 heures");
});

const key = (o: Partial<AccountKey>): AccountKey =>
  ({ harness: "vibe", logged_in: true, method: "api_key", provider: "mistral", email: "", organization: "", plan: "", expires_at: "", hint: "abcd", source: ".env", login: null, expected: NONE, setup: true, ...o });

test("the Mistral verdict says a key is there, by its last four characters, or that none is", () => {
  assert.deepEqual(keyVerdict(key({}), FR_TONGUE), { tone: "ok", text: "Clé …abcd" });
  assert.deepEqual(keyVerdict(key({ hint: "" }), FR_TONGUE), { tone: "ok", text: "Clé enregistrée" });
  assert.deepEqual(keyVerdict(key({ logged_in: false, hint: "" }), FR_TONGUE), { tone: "neutral", text: "Aucune clé" });
});

test("the Mistral facts are the key's end, where it is read from and the plan Vibe cached, never who", () => {
  const facts = (o: Partial<AccountKey>) => keyFacts(key(o), FR_TONGUE).map((f) => [f.label, f.value]);
  const unknown = "inconnue tant que Vibe n'a pas tourné";
  assert.deepEqual(facts({}), [["Clé", "…abcd"], ["Source", ".env"], ["Offre", unknown]]);
  assert.deepEqual(facts({ hint: "", source: "" }), [["Offre", unknown]]);
  assert.deepEqual(facts({ plan: "chat" }).at(-1), ["Offre", "abonnement"]);
  assert.deepEqual(facts({ plan: "api" }).at(-1), ["Offre", "API"]);
  assert.deepEqual(facts({ plan: "mistral_code" }).at(-1), ["Offre", "mistral_code"]);  // a type Vibe may add: said as it wrote it
});

test("the check says the key works and when, or why it does not", () => {
  const NOW_ = Date.parse("2026-11-09T10:12:00Z");
  const check = (o: Partial<AccountCheck>): AccountCheck => ({ account: key({}), ok: true, why: "", at: "2026-11-09T10:00:00Z", ...o });
  assert.equal(checkSaid(check({}), NOW_, FR_TONGUE), "La clé fonctionne (vérifiée il y a 12 min).");
  assert.equal(checkSaid(check({ ok: false, why: "Invalid API key" }), NOW_, FR_TONGUE), "La vérification a échoué : Invalid API key");
});

// Mistral Vibe's month: the allowance of a key, read at Mistral.
const month = (o: Partial<AccountQuotaWindow> = {}): AccountQuotaWindow => win({ kind: "month", used: 0.42, resets_at: "2026-12-14T09:00:00Z", ...o });
const vibe = (o: Partial<AccountQuota> = {}): AccountQuota => ({ reading: { seen_at: "2026-11-09T09:48:00Z", windows: [], source: "provider", session_name: "", blank: "" }, level: "ok", fresh: true, probed_at: null, problem: "", ...o } as AccountQuota);

test("the allowance of a key is unread, empty, a window, billed by use, or denied", () => {
  const read = (windows: AccountQuotaWindow[], blank: "" | "billed" | "denied") => vibe({ reading: { ...vibe().reading!, windows, blank } });
  assert.equal(allowanceOf(null), "unread");
  assert.equal(allowanceOf(vibe({ reading: null })), "unread");
  assert.equal(allowanceOf(read([], "")), "empty");
  assert.equal(allowanceOf(read([month()], "")), "windows");
  assert.equal(allowanceOf(read([], "billed")), "billed");
  assert.equal(allowanceOf(read([], "denied")), "denied");
});

test("the month is worded, and who read it is Mistral", () => {
  assert.deepEqual([quotaShort(month(), FR_TONGUE), quotaLabel(month(), FR_TONGUE)], ["mois", "forfait du mois"]);
  assert.equal(quotaSeen(vibe(), NOW, FR_TONGUE), "lu il y a 12 min chez Mistral");
  assert.equal(quotaSeen(vibe({ fresh: false }), NOW, FR_TONGUE), "lu il y a 12 min chez Mistral (périmé)");
});

test("past 100 %, a billed month says so; a refused one says nothing", () => {
  assert.equal(quotaBeyond(month({ beyond: "billed" }), FR_TONGUE), "au-delà : facturé à l'usage");
  assert.equal(quotaBeyond(month({ beyond: "refused" }), FR_TONGUE), "");
});

test("a closed month says when it starts again, and a closed week is not its business", () => {
  const closed = (kind: string) => vibe({ closed: { kind, until: "2026-12-14T09:00:00Z" } } as Partial<AccountQuota>);
  assert.equal(quotaClosed(closed("month"), NOW, "UTC", FR_TONGUE), "Forfait Mistral du mois atteint : repart le 14/12 09:00.");
  assert.equal(quotaClosed(closed("seven_day"), NOW, "UTC", FR_TONGUE), "");
  assert.equal(quotaClosed(vibe(), NOW, "UTC", FR_TONGUE), "");
});
