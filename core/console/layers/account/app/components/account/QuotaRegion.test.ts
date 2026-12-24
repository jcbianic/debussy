import { defineComponent, h, Suspense } from "vue";
import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { gateway, settle, startEach } from "../../../../../test/composable.ts";
import Region from "./QuotaRegion.vue";

startEach(import.meta.url);

// What NuxtPage is in the console: the Suspense a region that awaits its read stands under.
const Page = defineComponent({ render() { return h(Suspense, null, { default: () => h(Region) }); } });

const NOT_READ = { reading: null, level: "neutral", fresh: false, probed_at: null, problem: "", closed: null, pacing: { mode: "burn", kind: "seven_day", held: "" }, expected: { email: "", seen: "", seen_at: null, differs: false } };
async function shown(added: boolean, quota: unknown = NOT_READ) {
  gateway.on("GET /api/account/providers", [{ harness: "claude", name: "Claude Code", added }, { harness: "vibe", name: "Mistral Vibe", added: false }]);
  gateway.on("GET /api/account/quota", quota as object);
  gateway.on("POST /api/account/quota/probe", NOT_READ);
  gateway.on("GET /api/account/quota/history", { period: "24h", step: 300, start: "2026-11-08T12:00:00Z", end: "2026-11-09T12:00:00Z", since: "", series: [] });
  const m = await mount(Page);
  await settle();
  return m;
}

test("UX 88: with no provider added, a notice leads to the accounts, with nothing to measure, no pace and no history", async () => {
  const { find } = await shown(false);
  const notice = find("[data-test=quota-untracked]")!;
  assert.match(notice.textContent!, /Le quota n'est pas suivi sans provider\.\s*Ajouter un provider/);
  assert.equal(notice.querySelector("a")!.getAttribute("href"), "/account");
  for (const gone of ["account-quota", "quota-measure", "quota-pacing", "quota-history"]) assert.equal(find(`[data-test=${gone}]`), null, gone);
});

test("UX 88: a provider added shows its quota, said not read yet before a first reading", async () => {
  const { find } = await shown(true);
  assert.equal(find("[data-test=quota-untracked]"), null);
  assert.ok(find("[data-test=quota-measure]"));
  assert.ok(find("[data-test=quota-pacing]"));
  assert.equal(find("[data-test=quota-seen]")!.textContent, "pas encore lu");
});

test("the quota is not said unreadable while it is read: the region is drawn once it is", async () => {
  let answer = (_: unknown) => {};
  const { find } = await shown(true, () => new Promise((said) => { answer = said; }));
  assert.equal(!!find("[data-test=account-quota]"), false);
  answer(NOT_READ);
  await settle();
  assert.equal(find("[data-test=quota-seen]")!.textContent, "pas encore lu");
});
