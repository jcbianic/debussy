import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { gateway, nuxt, settle, startEach } from "../../../../../test/composable.ts";
import { CHANGES, SOURCE, WALKTHROUGH, WALKTHROUGH_OUTDATED, detail } from "../../../test/fixtures.ts";
import WalkthroughRegion from "./WalkthroughRegion.vue";

startEach(import.meta.url);


test("457:C4 the steps come from card-<n> and the anchors from card-diff-<n>, in one read of the diff, and every step is on the page", async () => {
  gateway.on("GET /api/cards/42", detail({ awaited: [], groups: [{ label: "Construction", types: [WALKTHROUGH] }] }));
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
  gateway.on("GET /api/cards/42", () => detail({ awaited: [], groups: [{ label: "Construction", types: [WALKTHROUGH] }], walked: [...walked] }));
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
  gateway.on("GET /api/cards/42", detail({ awaited: [], groups: [{ label: "Construction", types: [WALKTHROUGH] }] }));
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
const PENDING = { runs: [], messages: [{ id: null, at: "2026-12-17T10:00:00Z", sender: "director", sender_name: "director", body: "Pourquoi ?", state: "pending", run: "", files: [], preamble: "", text: "Pourquoi ?" }] };
const ANSWERED = { runs: [{ id: "r1", n: 1, status: "done", started_at: "2026-12-17T10:01:00Z", ended_at: "2026-12-17T10:02:00Z", cost_usd: 0.1, turns: 1, result: "Parce que le tri doit être stable.", stop_reason: "", expects: [], missing: [], cut: "", debussy: "", models: [], instructions: "", applied: true }], messages: [{ ...PENDING.messages[0], state: "delivered", run: "r1" }] };
const served = { s9: PENDING as { runs: unknown[]; messages: unknown[] } };
const asking = async () => {
  served.s9 = PENDING;
  gateway.on("GET /api/cards/42", detail({ awaited: [], groups: [{ label: "Construction", types: [WALKTHROUGH] }], agents: AGENTS as never }));
  gateway.on("GET /api/cards/42/diff", { card: 42, branch: "card-42", files: CHANGES, sources: [SOURCE], outdated: [] });
  gateway.on("GET /api/sessions/s9", () => ({ session: { id: "s9", name: "card-42-arch", status: "idle", owner: "director" }, ...served.s9 }));
  gateway.on("GET /api/sessions/s9/trace", { runs: [] });
  gateway.on("POST /api/cards/42/agents/arch/conversations", { outcome: "started", session: "s9" });
  const m = await mount(WalkthroughRegion, { card: "42", type: "walkthrough", n: 1 });
  await settle();
  return m;
};
const panel = () => document.querySelector("[data-slideover]") as HTMLElement;
const shown = () => !!document.querySelector("textarea[data-test=walk-ask-tell]");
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

test("548:C2 a draft that waits in the field stays: the address of another step does not replace it", async () => {
  const { findAll, unmount } = await asking();
  (findAll("[data-test=walk-ask]")[0] as HTMLElement).click();
  await settle();
  field().value = "Mon brouillon";
  field().dispatchEvent(new Event("input"));
  await settle();
  (findAll("[data-test=walk-ask-why]")[1] as HTMLElement).click();
  await settle();
  assert.equal(field().value, "Mon brouillon");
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

test("548:C5 the panel keeps the message marked as waiting until the answer, closed and opened again", async () => {
  const { findAll, unmount } = await asking();
  (findAll("[data-test=walk-ask]")[0] as HTMLElement).click();
  await settle();
  field().value = "Pourquoi ?";
  field().dispatchEvent(new Event("input"));
  await settle();
  document.querySelector("form[data-test=composer]")!.dispatchEvent(new Event("submit", { cancelable: true }));
  await settle();
  assert.match(panel().textContent!, /pas encore lu, le prochain run le lira/, "the message waits");
  panel().dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
  await settle();
  assert.equal(shown(), false, "the panel is closed");
  served.s9 = ANSWERED;
  (findAll("[data-test=walk-ask]")[1] as HTMLElement).click();
  await settle();
  const text = panel().textContent!;
  assert.match(text, /Parce que le tri doit être stable/, "the answer");
  assert.doesNotMatch(text, /pas encore lu/);
  assert.equal(document.querySelector("[data-test=walk-ask-nothing]"), null, "the thread is found, not begun again");
  assert.equal(gateway.to("POST /api/cards/42/agents/arch/conversations").length, 1);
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

const typeOnLine = async (text: string) => {
  (document.querySelector("[data-test=card-comment-add]") as HTMLElement).click();
  await settle();
  const f = document.querySelector("[data-test=card-composer] textarea") as HTMLTextAreaElement;
  f.value = text;
  f.dispatchEvent(new Event("input"));
  await settle();
};
const askLine = () => document.querySelector("[data-test=walk-ask-line]") as HTMLElement;

test("548:C1 « Poser la question » sits under the line's field, after « Ajouter à la revue », and ⌘↵ still adds to the review", async () => {
  const { find, unmount } = await asking();
  await typeOnLine("Et les doublons ?");
  const composer = find("[data-test=card-composer]")!;
  assert.ok(askLine(), "the button is there while the field is open");
  assert.ok(composer.compareDocumentPosition(askLine()) & Node.DOCUMENT_POSITION_FOLLOWING, "under the field");
  composer.dispatchEvent(new Event("submit", { cancelable: true }));
  await settle();
  assert.equal(find("[data-test=walk-bar-basket-count]")!.textContent!.trim(), "1");
  assert.equal(gateway.to("POST /api/cards/42/agents/arch/conversations").length, 0);
  assert.equal(askLine(), null, "the field closed, the button with it");
  unmount();
});

test("548:C3 a question typed on a line goes at once with its address and the rule, the field closes and the panel opens on it", async () => {
  const { find, unmount } = await asking();
  await typeOnLine("Pourquoi ce tri ?");
  askLine().click();
  await settle();
  const sent = gateway.to("POST /api/cards/42/agents/arch/conversations");
  assert.equal(sent.length, 1);
  assert.match((sent[0]!.body as { text: string }).text, /^Étape 1\/2 « .+ » · .+:\d+(–\d+)? : Pourquoi ce tri \?\n\nQuestion, pas un retour/);
  assert.equal(find("[data-test=card-composer]"), null, "the field is closed");
  assert.ok(shown(), "the panel is open");
  assert.match(panel().textContent!, /Pourquoi \?/, "on the message");
  assert.equal(gateway.to("POST /api/cards/42/review").length, 0);
  unmount();
});

test("548:C3 an empty field opens the panel on the lines' address, and sends nothing", async () => {
  const { unmount } = await asking();
  await typeOnLine("");
  askLine().click();
  await settle();
  assert.match(field().value, /^Étape 1\/2 « .+ » · .+:\d+(–\d+)? : $/);
  assert.equal(gateway.to("POST /api/cards/42/agents/arch/conversations").length, 0);
  unmount();
});

test("548:C3 a refusal keeps the field and its text, and says why", async () => {
  const { find, unmount } = await asking();
  gateway.on("POST /api/cards/42/agents/arch/conversations", () => { throw gateway.failure(409, "La carte est archivée."); });
  await typeOnLine("Pourquoi ?");
  askLine().click();
  await settle();
  assert.equal((find("[data-test=card-composer] textarea") as HTMLTextAreaElement).value, "Pourquoi ?");
  assert.ok(find("[data-test=walk-ask-line-failure]"), "the refusal is said under the button");
  assert.equal(shown(), false, "the panel stays closed");
  unmount();
});

test("548:C2 an address left as it was is not a draft: closed unwritten and opened on another step, or opened on another target, the field takes the new address", async () => {
  const { findAll, unmount } = await asking();
  (findAll("[data-test=walk-ask]")[0] as HTMLElement).click();
  await settle();
  assert.match(field().value, /^Étape 1\/2 /);
  panel().dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
  await settle();
  (findAll("[data-test=walk-ask]")[1] as HTMLElement).click();
  await settle();
  assert.match(field().value, /^Étape 2\/2 « .+ » : $/, "closed, then opened on the second step");
  (findAll("[data-test=walk-ask-why]")[0] as HTMLElement).click();
  await settle();
  assert.match(field().value, /^Étape 1\/2 « .+ », explication : $/, "the panel open, another target");
  unmount();
});

test("548:C6 a choice that is no longer among the agents is not said kept: the default is", async () => {
  const { findAll, unmount } = await asking();
  (findAll("[data-test=walk-ask]")[0] as HTMLElement).click();
  await settle();
  const select = document.querySelector("[data-test=walk-ask-agent]") as HTMLSelectElement;
  select.value = "dev";
  select.dispatchEvent(new Event("change"));
  await settle();
  unmount();
  gateway.on("GET /api/cards/42", detail({ awaited: [], groups: [{ label: "Construction", types: [WALKTHROUGH] }], agents: AGENTS.filter((a) => a.id !== "dev") as never }));
  const again = await mount(WalkthroughRegion, { card: "42", type: "walkthrough", n: 1 });
  await settle();
  (again.findAll("[data-test=walk-ask]")[0] as HTMLElement).click();
  await settle();
  assert.match(document.querySelector("[data-test=walk-ask-kept]")!.textContent!, /Par défaut/);
  again.unmount();
});

test("548:C3 a refusal is gone once the field closes, and only the field that was refused says it", async () => {
  const { find, unmount } = await asking();
  gateway.on("POST /api/cards/42/agents/arch/conversations", () => { throw gateway.failure(409, "La carte est archivée."); });
  await typeOnLine("Pourquoi ?");
  askLine().click();
  await settle();
  assert.ok(find("[data-test=walk-ask-line-failure]"));
  (find("[data-test=review-form-cancel]") as HTMLElement).click();
  await settle();
  assert.equal(find("[data-test=card-composer]"), null, "cancelled");
  await typeOnLine("");
  assert.ok(askLine(), "a field is open again");
  assert.equal(find("[data-test=walk-ask-line-failure]"), null, "not under the next field");
  unmount();
});

test("548:C3 while a question goes, a second click sends no second one", async () => {
  const { unmount } = await asking();
  let release = () => {};
  gateway.on("POST /api/cards/42/agents/arch/conversations", () => new Promise((r) => { release = () => r({ outcome: "started", session: "s9" }); }));
  await typeOnLine("Pourquoi ?");
  askLine().click();
  askLine().click();
  await settle();
  assert.equal(gateway.to("POST /api/cards/42/agents/arch/conversations").length, 1);
  assert.equal((askLine() as HTMLButtonElement).disabled, true);
  release();
  await settle();
  unmount();
});

test("548:C2 an address left as it was yields to the next after the agent changed with the panel open", async () => {
  const { findAll, unmount } = await asking();
  (findAll("[data-test=walk-ask]")[0] as HTMLElement).click();
  await settle();
  const select = document.querySelector("[data-test=walk-ask-agent]") as HTMLSelectElement;
  select.value = "dev";
  select.dispatchEvent(new Event("change"));
  await settle();
  (findAll("[data-test=walk-ask]")[1] as HTMLElement).click();
  await settle();
  assert.match(field().value, /^Étape 2\/2 « .+ » : $/, "the panel open, the other agent");
  panel().dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
  await settle();
  (findAll("[data-test=walk-ask-why]")[0] as HTMLElement).click();
  await settle();
  assert.match(field().value, /^Étape 1\/2 « .+ », explication : $/, "closed, then another target");
  unmount();
});

test("560:C5 where a verdict awaits, a comment waiting in the queue turns the bar's basket into the way to the verdict", async () => {
  const store = new Map<string, string>([["debussy:card:42:review", JSON.stringify([{ path: "core/tri.py", line: 5, side: "new", text: "un" }])]]);
  Object.defineProperty(globalThis, "sessionStorage", { configurable: true, value: { getItem: (k: string) => store.get(k) ?? null, setItem: (k: string, v: string) => { store.set(k, v); }, removeItem: (k: string) => { store.delete(k); } } });
  gateway.on("GET /api/cards/42", detail({ groups: [{ label: "Construction", types: [WALKTHROUGH] }] }));
  gateway.on("GET /api/cards/42/diff", { card: 42, branch: "card-42", files: CHANGES, sources: [SOURCE], outdated: WALKTHROUGH_OUTDATED });
  const { find, unmount } = await mount(WalkthroughRegion, { card: "42", type: "walkthrough", n: 1 });
  await settle();
  assert.equal(find("[data-test=walk-bar-basket]"), null);
  assert.match(find("[data-test=verdict-link]")!.textContent!, /Conclure au verdict \(1\)/);
  unmount();
});

test("624:C8 a visit deposited without legends opens with its anchors listed, and a click then ⇧J lead to them", async () => {
  const v = WALKTHROUGH.versions[0]!;
  const d = v.deposits[0]!;
  const at = (path: string, line: number) => ({ path, side: "new", line, end: line });
  const steps = [{ ...d.steps![0]!, anchors: [at("notes.md", 1), at("notes.md", 2), at("notes.md", 1), at("notes.md", 2)] }];
  gateway.on("GET /api/cards/42", detail({ awaited: [], groups: [{ label: "Construction", types: [{ ...WALKTHROUGH, versions: [{ ...v, deposits: [{ ...d, steps }] }] } as never] }] }));
  gateway.on("GET /api/cards/42/diff", { card: 42, branch: "card-42", files: CHANGES, sources: [SOURCE], outdated: [] });
  const { findAll, unmount } = await mount(WalkthroughRegion, { card: "42", type: "walkthrough", n: 1 });
  await settle();
  const scrolled: string[] = [];
  findAll("[data-test=walk-anchor]").forEach((a) => { (a as HTMLElement).scrollIntoView = () => { scrolled.push(a.id); }; });
  const links = findAll("[data-test=walk-chunk]") as HTMLElement[];
  assert.equal(links.length, 4);
  links[2]!.click();
  await settle();
  const acts = Object.assign({}, ...(nuxt.states.get("page-acts")!.value as (() => Record<string, (() => void) | undefined>)[]).map((a) => a()));
  acts["card.diff.hunkNext"]!();
  await settle();
  assert.deepEqual(scrolled, ["etape-1-ancre-3", "etape-1-ancre-4"]);
  assert.equal(findAll("[aria-current=location]")[0]!.id, "etape-1-lien-4");
  unmount();
});

test("624 the header's place button leads back to that piece's link in the list", async () => {
  const v = WALKTHROUGH.versions[0]!;
  const d = v.deposits[0]!;
  const at = (path: string, line: number) => ({ path, side: "new", line, end: line });
  const steps = [{ ...d.steps![0]!, anchors: [at("notes.md", 1), at("notes.md", 2)] }, { ...d.steps![0]!, anchors: [at("notes.md", 1)] }];
  gateway.on("GET /api/cards/42", detail({ awaited: [], groups: [{ label: "Construction", types: [{ ...WALKTHROUGH, versions: [{ ...v, deposits: [{ ...d, steps }] }] } as never] }] }));
  gateway.on("GET /api/cards/42/diff", { card: 42, branch: "card-42", files: CHANGES, sources: [SOURCE], outdated: [] });
  const { findAll, unmount } = await mount(WalkthroughRegion, { card: "42", type: "walkthrough", n: 1 });
  await settle();
  const buttons = findAll("button.card-walk__at") as HTMLElement[];
  assert.deepEqual(buttons.map((b) => b.textContent!.trim()), ["1/2", "2/2"], "none on the step of one anchor");
  buttons[1]!.click();
  await settle();
  assert.equal(document.activeElement?.id, "etape-1-lien-2");
  assert.equal(findAll("[aria-current=location]")[0]!.id, "etape-1-lien-2");
  unmount();
});
