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
  session: `s-${key}`, run: 1, state: "running", since: EPOCH, ended_at: null, cost_usd: 0, waits: "", ask: "Cadre la carte.\nEn détail.", said: "", failure: "", step: null, ...extra,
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
  serve([line("assignment:2", { state: "done", ended_at: "1970-01-01T00:01:00Z", waits: "Vivaldi" }), line("assignment:4", { depth: 2, by: "assignment:2", by_name: "Clara Schumann", persona: "Vivaldi" })]);
  const { findAll, unmount } = await mount(DelegationsRegion, { card: "42" });
  await settle();
  assert.match(findAll("[data-test=card-delegation]")[0]!.textContent!, /attend Vivaldi/);
  assert.doesNotMatch(findAll("[data-test=card-delegation]")[1]!.textContent!, /attend/);
  unmount();
});

test("the lines come as the brick orders them, and a delegation the brick says waits for no one does not say it", async () => {
  serve([line("assignment:2", { state: "done", ended_at: "1970-01-01T00:01:00Z", persona: "Un" }), line("assignment:3", { persona: "Deux" }), line("assignment:4", { depth: 2, by: "assignment:2", persona: "Trois" })]);
  const { findAll, unmount } = await mount(DelegationsRegion, { card: "42" });
  await settle();
  const blocks = findAll("[data-test=card-delegation]");
  assert.deepEqual(blocks.map((b) => /Un|Deux|Trois/.exec(b.querySelector(".deleg__name")!.textContent!)![0]), ["Un", "Deux", "Trois"]);
  assert.doesNotMatch(blocks[0]!.textContent!, /attend/);
  unmount();
});

test("a delegation that gave back at no cost still shows its cost", async () => {
  serve([line("assignment:2", { state: "done", ended_at: "1970-01-01T00:01:00Z", cost_usd: 0 })]);
  const { find, unmount } = await mount(DelegationsRegion, { card: "42" });
  await settle();
  assert.match(find(".deleg__state")!.textContent!, /\$\s?0|0[,.]00/);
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

test("a delegation with no step yet is quiet a minute after its run began", async () => {
  serve([line("assignment:2")]);
  const { findAll, unmount } = await mount(DelegationsRegion, { card: "42" });
  await tick(30_000);
  assert.equal(findAll("[data-test=card-delegation-quiet]").length, 0);
  await tick(31_000);
  assert.equal(findAll("[data-test=card-delegation-quiet]").length, 1);
  unmount();
});

// Unfolding (T3): the pill is a button; its steps are the session's own work region, read only while the block is open, one block open at a time.
const traced = (id: string) => {
  gateway.on(`GET /api/sessions/${id}`, { session: { id, name: id, status: "running", owner: "assignment:2" }, runs: [{ n: 1, id: "r1", status: "running", started_at: EPOCH, ended_at: null, cost_usd: 0, models: [], debussy: "", applied: null, turns: null, result: "" }], messages: [] });
  gateway.on(`GET /api/sessions/${id}/trace`, { runs: [{ id: "r1", steps: [{ say: "", say_size: 0, say_cut: false, tool: { name: "Read", arg: `${id}.md`, output: "", ok: true, input_size: 0, input_cut: false, output_size: 0, output_cut: false } }] }] });
};
const unfoldable = (ask = "Cadre la carte.\nEn détail.") => {
  serve([line("assignment:2", { ask, session: "s2" }), line("assignment:3", { ask, session: "s3" })]);
  traced("s2");
  traced("s3");
};
const toggles = (findAll: (s: string) => Element[]) => findAll("[data-test=card-delegation-toggle]") as HTMLButtonElement[];

test("a click on the pill unfolds the block (aria-expanded true, controls its steps), a second click folds it", async () => {
  unfoldable();
  const { find, findAll, unmount } = await mount(DelegationsRegion, { card: "42" });
  await settle();
  const [first] = toggles(findAll);
  assert.equal(first!.getAttribute("aria-expanded"), "false");
  first!.click();
  await settle();
  assert.equal(first!.getAttribute("aria-expanded"), "true");
  const panel = find(`#${first!.getAttribute("aria-controls")}`)!;
  assert.match(panel.textContent!, /s2\.md/);
  first!.click();
  await settle();
  assert.equal(first!.getAttribute("aria-expanded"), "false");
  assert.equal(find("[data-test=work]"), null);
  unmount();
});

test("unfolding a second block folds the first", async () => {
  unfoldable();
  const { findAll, unmount } = await mount(DelegationsRegion, { card: "42" });
  await settle();
  const [a, b] = toggles(findAll);
  a!.click();
  await settle();
  b!.click();
  await settle();
  assert.deepEqual(toggles(findAll).map((t) => t.getAttribute("aria-expanded")), ["false", "true"]);
  assert.equal(findAll("[data-test=work]").length, 1);
  unmount();
});

test("a folded block reads no trace; an unfolded one does", async () => {
  unfoldable();
  const { findAll, unmount } = await mount(DelegationsRegion, { card: "42" });
  await settle();
  assert.equal(gateway.to("GET /api/sessions/s2/trace").length, 0);
  assert.equal(gateway.to("GET /api/sessions/s3/trace").length, 0);
  toggles(findAll)[0]!.click();
  await settle();
  assert.ok(gateway.to("GET /api/sessions/s2/trace").length >= 1);
  assert.equal(gateway.to("GET /api/sessions/s3/trace").length, 0);
  unmount();
});

test("the whole request shows only once the block is unfolded", async () => {
  unfoldable("Cadre la carte.\nEn détail ici.");
  const { find, findAll, unmount } = await mount(DelegationsRegion, { card: "42" });
  await settle();
  assert.equal(find("[data-test=card-delegation-ask-full]"), null);
  assert.doesNotMatch(find("[data-test=card-delegations]")!.textContent!, /En détail ici/);
  toggles(findAll)[0]!.click();
  await settle();
  assert.match(find("[data-test=card-delegation-ask-full]")!.textContent!, /Cadre la carte\.\s*En détail ici\./);
  unmount();
});

test("a delegation held by the sleep and resumed carries the mark that says so", async () => {
  serve([line("assignment:2", { resumed: "sleep" }), line("assignment:3")]);
  const { findAll, unmount } = await mount(DelegationsRegion, { card: "42" });
  const marks = findAll("[data-test=card-delegation-resumed]");
  assert.equal(marks.length, 1);
  assert.match(marks[0]!.textContent!, /coupée par la veille, reprise/);
  unmount();
});
