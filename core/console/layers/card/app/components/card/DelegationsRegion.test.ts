// The block of delegations at the end of a card's conversation, as a region (card 453): one line per delegation the brick shows, read under its own key and again when the card says an agent
// began or stopped working on it. Nothing when none is shown.
import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { gateway, settle, startEach, tick } from "../../../../../test/composable.ts";
import DelegationsRegion from "./DelegationsRegion.vue";

startEach(import.meta.url);

const EPOCH = "1970-01-01T00:00:00Z";
const detail = (at_work: unknown[] = []) => ({ card: { id: 42 }, activity: { word: "run", active: true, cost_usd: 1, paused_since: null, at_work }, journal: [], handler: { id: "s-card-42", status: "running", runs: 1, pending: 0 } });
const line = (key: string, extra: Record<string, unknown> = {}) => ({
  key, name: `${key} · pour card-handler`, agent: key, persona: key === "assignment:2" ? "Clara Schumann" : "Louise Farrenc", title: "Product Owner", has_face: false, depth: 1, by: "assignment:1", by_name: "Bach",
  session: `s-${key}`, run: 1, state: "running", since: EPOCH, ended_at: null, cost_usd: 0, ask: "Cadre la carte.\nEn détail.", said: "", failure: "", step: null, ...extra,
});
const serve = (delegations: unknown[], at_work: unknown[] = []) => {
  gateway.on("GET /api/cards/42", detail(at_work));
  gateway.on("GET /api/cards/42/delegations", { card: 42, delegations });
};

test("with no delegation shown, nothing is drawn", async () => {
  serve([]);
  const { find, unmount } = await mount(DelegationsRegion, { card: "42" });
  await settle();
  assert.equal(find("[data-test=card-delegations]"), null);
  unmount();
});

test("a block for each delegation: its face's name, what it is asked on one line, its state and its time, and a head that counts them", async () => {
  serve([line("assignment:2"), line("assignment:3", { state: "done", ended_at: "1970-01-01T00:02:00Z", cost_usd: 0.5 })]);
  const { find, findAll, unmount } = await mount(DelegationsRegion, { card: "42" });
  await tick(65_000);
  const blocks = findAll("[data-test=card-delegation]");
  assert.equal(blocks.length, 2);
  assert.match(blocks[0]!.textContent!, /Clara Schumann/);
  assert.match(blocks[0]!.textContent!, /travaille/);
  assert.match(blocks[0]!.textContent!, /1 min 05 s/, "the time moves with the clock, no reload");
  assert.match(blocks[0]!.querySelector("[data-test=card-delegation-ask]")!.textContent!, /^Cadre la carte\.$/);
  assert.match(blocks[1]!.textContent!, /a rendu/);
  assert.match(blocks[1]!.textContent!, /2 min 00 s/);
  assert.match(blocks[1]!.textContent!, /\$0\.50/);
  assert.match(find("[data-test=card-delegations-head]")!.textContent!, /Délégations.*1 travaille.*1 a rendu/);
  unmount();
});

test("a delegation of the second level says whom it works for", async () => {
  serve([line("assignment:2"), line("assignment:4", { depth: 2, by: "assignment:2", by_name: "Clara Schumann" })]);
  const { findAll, unmount } = await mount(DelegationsRegion, { card: "42" });
  await settle();
  const [first, second] = findAll("[data-test=card-delegation]");
  assert.doesNotMatch(first!.textContent!, /pour /);
  assert.match(second!.textContent!, /pour Clara Schumann/);
  unmount();
});

test("the link leads to the delegate's conversation and is named in full", async () => {
  serve([line("assignment:2")]);
  const { find, unmount } = await mount(DelegationsRegion, { card: "42" });
  await settle();
  const link = find("[data-test=card-delegation-open]")!;
  assert.equal(link.getAttribute("aria-label"), "Ouvrir la conversation de Clara Schumann");
  assert.match(link.getAttribute("href") ?? "", /\/observability\/sessions\/s-assignment%3A2$/);
  unmount();
});

test("a delegation that gave back and still has its own delegate shown says « attend … »", async () => {
  serve([line("assignment:2", { state: "done", ended_at: "1970-01-01T00:01:00Z" }), line("assignment:4", { depth: 2, by: "assignment:2", by_name: "Clara Schumann", persona: "Vivaldi" })]);
  const { findAll, unmount } = await mount(DelegationsRegion, { card: "42" });
  await settle();
  assert.match(findAll("[data-test=card-delegation]")[0]!.textContent!, /attend Vivaldi/);
  unmount();
});

test("when the card says an agent began working on it, the delegations are read again", async () => {
  let at_work: unknown[] = [];
  gateway.on("GET /api/cards/42", () => detail(at_work));
  gateway.on("GET /api/cards/42/delegations", { card: 42, delegations: [] });
  const { unmount } = await mount(DelegationsRegion, { card: "42" });
  await settle();
  const reads = () => gateway.to("GET /api/cards/42/delegations").length;
  assert.equal(reads(), 1);
  at_work = [{ agent: "po", agent_name: "Clara Schumann", session: "s-2" }];
  await tick(2000);
  await tick(2000);
  assert.equal(reads(), 2);
  unmount();
});

test("the status announces the transitions with the name, never the time", async () => {
  let delegations = [line("assignment:2")];
  gateway.on("GET /api/cards/42", () => detail(delegations.filter((d) => d.state === "running").map((d) => ({ session: d.session }))));
  gateway.on("GET /api/cards/42/delegations", () => ({ card: 42, delegations }));
  const { find, unmount } = await mount(DelegationsRegion, { card: "42" });
  await settle();
  const status = () => find("[role=status]")!.textContent!.trim();
  assert.equal(status(), "Clara Schumann travaille");
  await tick(30_000);
  assert.equal(status(), "Clara Schumann travaille", "the time that moves is no announcement");
  delegations = [line("assignment:2", { state: "done", ended_at: "1970-01-01T00:01:00Z" })];
  await tick(2000);
  await tick(2000);
  assert.equal(status(), "Clara Schumann a rendu");
  unmount();
});

const step = (text: string, at = EPOCH) => ({ kind: "tool", line: text, at });

test("while a delegation works its last step is read every 2 s and the line follows it; once it gave back, nothing is read again", async () => {
  let delegations = [line("assignment:2", { step: step("Read docs/GLOSSARY.md") })];
  gateway.on("GET /api/cards/42", () => detail(delegations.filter((d) => d.state === "running").map((d) => ({ session: d.session }))));
  gateway.on("GET /api/cards/42/delegations", () => ({ card: 42, delegations }));
  const { find, unmount } = await mount(DelegationsRegion, { card: "42" });
  await settle();
  const reads = () => gateway.to("GET /api/cards/42/delegations").length;
  assert.match(find("[data-test=card-delegation-doing]")!.textContent!, /Travaille… · Read docs\/GLOSSARY\.md/);
  const before = reads();
  delegations = [line("assignment:2", { step: step("Edit src/a.ts") })];
  await tick(2000);
  assert.equal(reads(), before + 1);
  assert.match(find("[data-test=card-delegation-doing]")!.textContent!, /Edit src\/a\.ts/);
  delegations = [line("assignment:2", { state: "done", ended_at: "1970-01-01T00:01:00Z", said: "Voici le plan." })];
  await tick(2000);
  await tick(2000);
  const after = reads();
  await tick(10_000);
  assert.equal(reads(), after, "no read once nothing works");
  assert.equal(find("[data-test=card-delegation-doing]"), null);
  assert.match(find("[data-test=card-delegation-hint]")!.textContent!, /Voici le plan\./);
  unmount();
});

test("at rest, with a delegation that gave back, no read is made again", async () => {
  serve([line("assignment:2", { state: "done", ended_at: "1970-01-01T00:01:00Z" })]);
  const { unmount } = await mount(DelegationsRegion, { card: "42" });
  await settle();
  const reads = () => gateway.to("GET /api/cards/42/delegations").length;
  const first = reads();
  await tick(20_000);
  assert.equal(reads(), first);
  unmount();
});

test("a minute after its last step, « rien depuis 1 min » shows; a step with no time shows nothing", async () => {
  serve([line("assignment:2", { step: step("Read x", "1970-01-01T00:00:00Z") }), line("assignment:3", { step: step("Read y", "") })]);
  const { findAll, unmount } = await mount(DelegationsRegion, { card: "42" });
  await tick(30_000);
  assert.equal(findAll("[data-test=card-delegation-quiet]").length, 0);
  await tick(31_000);
  const quiet = findAll("[data-test=card-delegation-quiet]");
  assert.equal(quiet.length, 1);
  assert.match(quiet[0]!.textContent!, /rien depuis 1 min/);
  unmount();
});
