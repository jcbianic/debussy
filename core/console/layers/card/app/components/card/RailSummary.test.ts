import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { CardDetail } from "../../utils/cards.ts";
import RailSummary from "./RailSummary.vue";

const NOW = Date.parse("2026-11-14T12:00:00Z");
const stage = (...status: string[]) => ({ stage: "", label: "", status: "current", seconds: 0, steps: status.map((s, i) => ({ state: `s${i}`, label: `Étape ${i}`, status: s, visits: [], seconds: 0 })) });
const detail = (word: string, more: Partial<CardDetail> = {}): CardDetail => ({
  card: { id: 1, archived_at: null, state: "build" },
  activity: { word, since: "2026-11-14T11:00:00Z", progress: "", cost_usd: 1.5 },
  awaited: [], waiting: [], course: [stage("visited", "current", "never")], groups: [],
  ...more,
}) as unknown as CardDetail;

test("it says what the card does and since when, where it is on its course, and what it cost", async () => {
  const { find, findAll } = await mount(RailSummary, { detail: detail("running"), links: {}, now: NOW });
  assert.match(find("[data-test=rail-activity]")!.textContent!, /En cours\s*depuis 1 h/);
  assert.match(find("[data-test=rail-course]")!.textContent!, /Étape 1\s*étape 2\/3/);
  assert.deepEqual(findAll(".rail-steps i").map((i) => i.getAttribute("data-status")), ["visited", "current", "never"]);
  assert.equal(find("[data-test=rail-total]")!.textContent, "$1.50");
  assert.equal(find("[data-test=rail-action]"), null);   // nothing waits for the Director
});

test("what it awaits is said, and its gesture opens the tab where it is answered", async () => {
  const awaits = detail("awaits", { awaited: [{ label: "Verdict de cadrage", deposits: [{ type: "framing" }] }] as never, groups: [{ label: "", types: [{ type: "framing", label: "Le cadrage", form: "file", count: 1, open: 0, versions: [] }] }] as never });
  const { find, emitted } = await mount(RailSummary, { detail: awaits, links: {}, now: NOW });
  assert.match(find("[data-test=rail-sub]")!.textContent!, /attend : Verdict de cadrage/);
  (find("[data-test=rail-action]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.open, [["framing"]]);
});

test("an open pull request is opened in another tab, with its link, not by the console", async () => {
  const groups = [{ label: "", types: [{ type: "pr", label: "La PR", form: "link", count: 1, versions: [{ n: 1, deposits: [{ id: 7, name: "pr", url: "https://x/pull/7" }] }] }] }] as never;
  const { find } = await mount(RailSummary, { detail: detail("running", { groups }), links: { 7: { id: 7, pull: true, state: "open", title: "" } }, now: NOW });
  const a = find("[data-test=rail-action]")!;
  assert.equal(a.getAttribute("href"), "https://x/pull/7");
  assert.match(a.textContent!, /Ouvrir la PR/);
});

test("its last progress is said when nothing is awaited; a card with no course says no step", async () => {
  const { find } = await mount(RailSummary, { detail: detail("running", { activity: { word: "running", since: "", progress: "Plan validé.", cost_usd: 0 } as never, course: [] }), links: {}, now: NOW });
  assert.equal(find("[data-test=rail-sub]")!.textContent, "Plan validé.");
  assert.equal(find("[data-test=rail-course]"), null);
});

test("a card whose handler was stopped for a missing tool says why, in place of its last progress", async () => {
  const stopped = detail("failed", { activity: { word: "failed", since: "", progress: "Plan validé.", cost_usd: 0, failure: "outils manquants : Bash" } as never });
  const { find } = await mount(RailSummary, { detail: stopped, links: {}, now: NOW });
  assert.match(find("[data-test=rail-activity]")!.textContent!, /En échec/);
  assert.equal(find("[data-test=rail-sub]")!.textContent, "outils manquants : Bash");
});

test("what a card waits for besides the Director is said under its title, after what it awaits", async () => {
  const { find } = await mount(RailSummary, { detail: detail("queued", { activity: { word: "queued", since: "", progress: "Plan validé.", cost_usd: 0, waits_for: "job", waits_on: "415 « x », en file n° 2" } as never, course: [] }), links: {}, now: NOW });
  assert.equal(find("[data-test=rail-sub]")!.textContent, "Job 415 « x », en file n° 2");
});

test("a handed card says in the rail that its stage steward has it, never the state's id", async () => {
  const { find } = await mount(RailSummary, { detail: detail("handed", { activity: { word: "handed", since: "", progress: "", cost_usd: 0, waits_for: "stage", waits_on: "landing", kept_by: "stage-x" } as never, course: [] }), links: {}, now: NOW });
  assert.equal(find("[data-test=rail-activity] b")!.textContent, "En charge");
  assert.equal(find("[data-test=rail-sub]")!.textContent, "Son stage steward l'a en charge");
});
