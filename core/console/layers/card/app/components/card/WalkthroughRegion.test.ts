// The walkthrough's region on the fake gateway (ADR 0104 D3): the steps come from the card's read, the anchors' rows from the diff's, in one read of each; the keys move the step.
import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { gateway, settle, startEach } from "../../../../../test/composable.ts";
import { CHANGES, SOURCE, WALKTHROUGH, WALKTHROUGH_OUTDATED, detail } from "../../../test/fixtures.ts";
import WalkthroughRegion from "./WalkthroughRegion.vue";

startEach(import.meta.url);


test("457:C4 the steps come from card-<n> and the anchors from card-diff-<n>, in one read of the diff, and every step is on the page", async () => {
  gateway.on("GET /api/cards/42", detail({ groups: [{ label: "Construction", types: [WALKTHROUGH] }] }));
  gateway.on("GET /api/cards/42/diff", { card: 42, branch: "card-42", files: CHANGES, sources: [SOURCE], outdated: WALKTHROUGH_OUTDATED });
  const { find, findAll, unmount } = await mount(WalkthroughRegion, { card: "42", type: "walkthrough", n: 1 });
  await settle();
  assert.equal(findAll("[data-test=walk-step]").length, 2);
  assert.match(find("[data-test=walk-title]")!.textContent!, /Le tri/);
  assert.equal(findAll("[data-test=walk-row]").length, 3 + 3, "every step draws its rows, the moved anchor none");
  assert.equal(gateway.to("GET /api/cards/42/diff").length, 1);
  assert.equal(findAll("[data-test=walk-outdated]").length, 1);
  unmount();
});

test("527:C4 a click on a step's box writes the validation on the card and the count reads it back", async () => {
  const walked: string[] = [];
  gateway.on("GET /api/cards/42", () => detail({ groups: [{ label: "Construction", types: [WALKTHROUGH] }], walked: [...walked] }));
  gateway.on("GET /api/cards/42/diff", { card: 42, branch: "card-42", files: CHANGES, sources: [SOURCE], outdated: [] });
  gateway.on("POST /api/cards/42/walk", () => { walked.push("p1"); return { entry: {} }; });
  const { find, findAll, unmount } = await mount(WalkthroughRegion, { card: "42", type: "walkthrough", n: 1 });
  await settle();
  (findAll("[data-test=walk-seen]")[0] as HTMLElement).click();
  await settle();
  assert.deepEqual(gateway.to("POST /api/cards/42/walk").map((x) => x.body), [{ artifact: 21, step: 1, on: true }]);
  assert.match(find("[data-test=walk-bar-count]")!.textContent!, /1 \/ 2 validées/);
  unmount();
});

test("527:C5 a comment put on a line of the visit waits in the bar's basket, and one send posts it", async () => {
  gateway.on("GET /api/cards/42", detail({ groups: [{ label: "Construction", types: [WALKTHROUGH] }] }));
  gateway.on("GET /api/cards/42/diff", { card: 42, branch: "card-42", files: CHANGES, sources: [SOURCE], outdated: [] });
  gateway.on("POST /api/cards/42/review", { count: 1, told: "ok", why: "" });
  const store = new Map<string, string>();
  Object.defineProperty(globalThis, "sessionStorage", { configurable: true, value: { getItem: (k: string) => store.get(k) ?? null, setItem: (k: string, v: string) => { store.set(k, v); }, removeItem: (k: string) => { store.delete(k); } } });
  const { find, findAll, unmount } = await mount(WalkthroughRegion, { card: "42", type: "walkthrough", n: 1 });
  await settle();
  (find("[data-test=card-comment-add]") as HTMLElement).click();
  await settle();
  const field = find("[data-test=card-composer] textarea") as HTMLTextAreaElement;
  field.value = "Et les doublons ?";
  field.dispatchEvent(new Event("input"));
  await settle();
  find("[data-test=card-composer]")!.dispatchEvent(new Event("submit", { cancelable: true }));
  await settle();
  assert.equal(find("[data-test=walk-bar-basket-count]")!.textContent!.trim(), "1");
  assert.ok(findAll("[data-test=card-note-queued]").length >= 1, "under the line, under every anchor that draws it");
  (find("[data-test=walk-bar-basket]") as HTMLElement).click();
  await settle();
  assert.deepEqual(gateway.to("POST /api/cards/42/review").map((x) => (x.body as { text: string }[]).map((c) => c.text)), [["Et les doublons ?"]]);
  assert.equal(find("[data-test=walk-bar-basket-count]")!.textContent!.trim(), "0");
  unmount();
});

const AGENTS = [
  { id: "dev", name: "Fauré", title: "Développeur", description: "", has_face: false, session: "s1", status: "done", interventions: 1, sessions: [] },
  { id: "arch", name: "Farrenc", title: "Architecte", description: "", has_face: false, session: "s2", status: "done", interventions: 1, sessions: [] },
  { id: "", name: "Sans agent", title: "", description: "", has_face: false, session: "", status: "done", interventions: 0, sessions: [] },
];
const asking = async () => {
  gateway.on("GET /api/cards/42", detail({ groups: [{ label: "Construction", types: [WALKTHROUGH] }], agents: AGENTS as never }));
  gateway.on("GET /api/cards/42/diff", { card: 42, branch: "card-42", files: CHANGES, sources: [SOURCE], outdated: [] });
  gateway.on("GET /api/sessions/s9", { session: { id: "s9", name: "card-42-arch", status: "idle", owner: "director" }, runs: [], messages: [] });
  gateway.on("GET /api/sessions/s9/trace", { runs: [] });
  gateway.on("POST /api/cards/42/agents/arch/conversations", { outcome: "started", session: "s9" });
  const m = await mount(WalkthroughRegion, { card: "42", type: "walkthrough", n: 1 });
  await settle();
  return m;
};
const field = () => document.querySelector("textarea[data-test=walk-ask-tell]") as HTMLTextAreaElement;

test("548:C1 each step offers « Poser une question » after its validation buttons, its explanation the icon", async () => {
  const { findAll, unmount } = await asking();
  const steps = findAll("[data-test=walk-step]");
  assert.equal(steps.length, 2);
  for (const s of steps) {
    assert.ok(s.querySelector("[data-test=walk-actions] > [data-test=walk-ask]:last-child"), "after the validation buttons");
    assert.ok(s.querySelector("[data-test=walk-why] [data-test=walk-ask-why]"));
  }
  unmount();
});

test("548:C2 the panel opens on the architect, the field begun with the address", async () => {
  const { findAll, unmount } = await asking();
  (findAll("[data-test=walk-ask-why]")[1] as HTMLElement).click();
  await settle();
  assert.equal((document.querySelector("[data-test=walk-ask-agent]") as HTMLSelectElement).value, "arch");
  assert.equal(document.querySelectorAll("[data-test=walk-ask-agent] option").length, 2, "« Sans agent » is not asked");
  assert.match(field().value, /^Étape 2\/2 « .+ », explication : $/);
  unmount();
});

test("548:C4 a question goes to the agent's conversations alone, with its address and the rule: no walk, no review", async () => {
  const { findAll, unmount } = await asking();
  (findAll("[data-test=walk-ask]")[0] as HTMLElement).click();
  await settle();
  field().value = `${field().value}Pourquoi ce tri ?`;
  field().dispatchEvent(new Event("input"));
  await settle();
  document.querySelector("form[data-test=composer]")!.dispatchEvent(new Event("submit", { cancelable: true }));
  await settle();
  const sent = gateway.to("POST /api/cards/42/agents/arch/conversations");
  assert.equal(sent.length, 1);
  assert.match((sent[0]!.body as { text: string }).text, /^Étape 1\/2 « .+ » : Pourquoi ce tri \?\n\nQuestion, pas un retour/);
  assert.equal(gateway.to("POST /api/cards/42/walk").length + gateway.to("POST /api/cards/42/review").length, 0);
  unmount();
});

test("548:C5 the panel draws the agent's conversation again once closed and opened", async () => {
  const { findAll, unmount } = await asking();
  (findAll("[data-test=walk-ask]")[0] as HTMLElement).click();
  await settle();
  field().value = "Pourquoi ?";
  field().dispatchEvent(new Event("input"));
  await settle();
  document.querySelector("form[data-test=composer]")!.dispatchEvent(new Event("submit", { cancelable: true }));
  await settle();
  assert.ok(gateway.to("GET /api/sessions/s9").length >= 1, "the session born is read");
  (findAll("[data-test=walk-ask]")[1] as HTMLElement).click();
  await settle();
  assert.ok(gateway.to("GET /api/sessions/s9").length >= 1);
  assert.equal(document.querySelector("[data-test=walk-ask-nothing]"), null, "the thread is found, not begun again");
  unmount();
});

test("548:C6 the agent chosen is kept in its cookie and is the default when the region mounts again", async () => {
  const first = await asking();
  (first.findAll("[data-test=walk-ask]")[0] as HTMLElement).click();
  await settle();
  const select = document.querySelector("[data-test=walk-ask-agent]") as HTMLSelectElement;
  select.value = "dev";
  select.dispatchEvent(new Event("change"));
  await settle();
  assert.match(document.querySelector("[data-test=walk-ask-kept]")!.textContent!, /retenu/);
  first.unmount();
  const second = await asking();
  (second.findAll("[data-test=walk-ask]")[0] as HTMLElement).click();
  await settle();
  assert.equal((document.querySelector("[data-test=walk-ask-agent]") as HTMLSelectElement).value, "dev");
  second.unmount();
});
