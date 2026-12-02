import { test } from "node:test";
import assert from "node:assert/strict";
import { allowanceOf, quotaBeyond, quotaClosed, quotaLabel, quotaSeen, quotaShort, quotaWorst, type AccountQuota, type AccountQuotaWindow } from "./account.ts";
import { tongueOf } from "../../../../test/i18n.ts";
const FR_TONGUE = tongueOf("fr");
const NOW = Date.parse("2026-11-09T10:00:00Z");
const win = (o: Partial<AccountQuotaWindow>): AccountQuotaWindow => ({ kind: "seven_day", used: 0.5, resets_at: "", status: "allowed", reset: false, level: "ok", target: null, pace: "unknown", ...o });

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

test("the pill's dot takes the worst level, and ignores what has none", () => {
  assert.equal(quotaWorst("ok", "warn"), "warn");
  assert.equal(quotaWorst("bad", "ok", null, undefined), "bad");
  assert.equal(quotaWorst("neutral", "ok"), "ok");
  assert.equal(quotaWorst(null), "neutral");
  assert.equal(quotaWorst(), "neutral");
});
