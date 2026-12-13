import { test } from "node:test";
import assert from "node:assert/strict";
import { nextTick } from "vue";
import { mount } from "../../../../../test/mount.ts";
import { relationsFixture } from "../../../../../test/relations.ts";
import Relations from "./Relations.vue";
import { cardRelationsAt, cardRelationsLayout } from "../../utils/cardRelations.ts";
const cardRelationsAtFor = (r: ReturnType<typeof card>, min: number) => cardRelationsAt(r, Date.parse(`2026-11-19T10:${String(min).padStart(2, "0")}:00Z`), "assignment:2");

const { card, message, T, mission, instruments, servers, deposit, artifact } = relationsFixture;
const click = (el: Element | null) => el!.dispatchEvent(new Event("click", { bubbles: true }));
const nodes = (find: (s: string) => Element | null, key: string) => find(`[data-test=relations-node][data-key="${key}"]`);

test("the handler is at the centre, the Director on top and a bubble per delegation, numbered in the order they came in", async () => {
  const { find, findAll } = await mount(Relations, { relations: card(3), centre: "assignment:1", selected: null });
  assert.equal(findAll("[data-test=relations-node]").length, 5);
  assert.equal(nodes(find, "assignment:1")!.getAttribute("data-center"), "true");
  assert.equal(nodes(find, "director")!.getAttribute("data-hue"), "director");
  assert.deepEqual(findAll("[data-slot=right] [data-test=relations-entered]").map((e) => e.textContent), ["1", "2", "3"]);
  assert.equal(find("[data-key=director][data-test=relations-node] [data-test=relations-entered]"), null, "only the delegations are numbered");
});

test("each state is drawn its own way: active, paused, done with a tick, failed, archived", async () => {
  const r = card(4);
  const states = ["running", "idle", "done", "failed"];
  r.parties.slice(2).forEach((p, i) => { p.states = [{ at: T(0), state: states[i] }] as never; });
  r.parties[1]!.states = [{ at: T(0), state: "archived" }] as never;
  const { find, findAll } = await mount(Relations, { relations: r, centre: "assignment:1", selected: null });
  assert.deepEqual(["assignment:2", "assignment:3", "assignment:4", "assignment:5", "assignment:1"].map((k) => nodes(find, k)!.getAttribute("data-state")), ["running", "idle", "done", "failed", "archived"]);
  assert.equal(findAll("[data-test=relations-breath]").length, 1, "only the active one rings");
  assert.equal(findAll("[data-test=relations-done]").length, 1);
  assert.equal(findAll("[data-test=relations-edge][data-live]").length, 1, "its line is dashed");
});

test("a party with two sessions says so; one with a face of the instance draws it, the others a glyph", async () => {
  const r = card(2);
  Object.assign(r.parties[2]!, { sessions: 2, agent: "architect", has_face: true });
  const { find } = await mount(Relations, { relations: r, centre: "assignment:1", selected: null });
  assert.equal(find("[data-test=relations-node][data-key='assignment:2'] [data-test=relations-sessions]")!.textContent, "2 sessions");
  assert.equal(find("[data-test=relations-node][data-key='assignment:3'] [data-test=relations-sessions]"), null);
  assert.equal(find("[data-test=relations-node][data-key='assignment:2'] image")!.getAttribute("href"), "/api/agents/architect/face");
  assert.equal(find("[data-test=relations-node][data-key='assignment:3'] image"), null);
  assert.ok(find("[data-test=relations-node][data-key='assignment:3'] [data-test=relations-glyph]"));
});

test("510:C5 a face that fails to load gives way to the glyph", async () => {
  const r = card(2);
  Object.assign(r.parties[2]!, { agent: "architect", has_face: true });
  const { find } = await mount(Relations, { relations: r, centre: "assignment:1", selected: null });
  const node = "[data-test=relations-node][data-key='assignment:2']";
  find(`${node} image`)!.dispatchEvent(new Event("error"));
  await nextTick();
  assert.ok(find(`${node} image`) === null);
  assert.ok(find(`${node} [data-test=relations-glyph]`));
});

test("a bubble or a line asks for its exchange; the centre is named too; Escape lets go", async () => {
  const { find, emitted } = await mount(Relations, { relations: card(2), centre: "assignment:1", selected: null });
  click(nodes(find, "assignment:2"));
  click(find("[data-test=relations-edge][data-key='assignment:3']"));
  click(nodes(find, "assignment:1"));
  assert.deepEqual(emitted.select!.map((a) => a[0]), ["assignment:2", "assignment:3", "assignment:1"]);
});

const key = (el: Element | null, k: string, o: KeyboardEventInit = {}) => el!.dispatchEvent(new KeyboardEvent("keydown", { key: k, bubbles: true, ...o }));

test("a double-click or Enter on a delegation asks to make it the centre; the Director and the centre itself are not taken", async () => {
  const { find, emitted } = await mount(Relations, { relations: card(2), centre: "assignment:1", selected: null });
  nodes(find, "assignment:3")!.dispatchEvent(new Event("dblclick", { bubbles: true }));
  key(nodes(find, "assignment:2"), "Enter");
  nodes(find, "director")!.dispatchEvent(new Event("dblclick", { bubbles: true }));
  key(nodes(find, "director"), "Enter");
  key(nodes(find, "assignment:1"), "Enter");
  assert.deepEqual(emitted.recentre!.map((a) => a[0]), ["assignment:3", "assignment:2"]);
});

test("Backspace and Alt+← ask to go up; Escape lets go of a choice first, and goes up when nothing is chosen", async () => {
  const { find, emitted, set } = await mount(Relations, { relations: card(2), centre: "assignment:1", selected: "assignment:2" });
  key(nodes(find, "assignment:2"), "Escape");
  assert.equal(emitted.select!.at(-1)![0], null, "a choice is let go first");
  assert.equal(emitted.up, undefined);
  await set({ selected: null });
  key(nodes(find, "assignment:2"), "Escape");
  key(nodes(find, "assignment:2"), "Backspace");
  key(nodes(find, "assignment:2"), "ArrowLeft", { altKey: true });
  key(nodes(find, "assignment:2"), "ArrowLeft");
  assert.equal(emitted.up!.length, 3);
});

test("a delegation at the centre has on top its owner, who set it off, with the way back; the breadcrumb is the chain down to it", async () => {
  const { find, findAll, emitted } = await mount(Relations, { relations: card(3), centre: "assignment:3", selected: null });
  assert.equal(nodes(find, "assignment:3")!.getAttribute("data-center"), "true");
  assert.equal(find("[data-slot=top]")!.getAttribute("data-key"), "assignment:1");
  assert.equal(findAll("[data-slot=right]").length, 0);
  assert.match(find("[data-slot=top]")!.textContent!, /l'a déclenché · 11:01/);
  assert.match(find("[data-test=relations-note]")!.textContent!, /d2 n'a parlé qu'à card-42 : aucune sous-délégation sur cette carte/);
  assert.equal(find("[data-test=relations-crumbs]")!.textContent!, "card-42d2");
  assert.equal(find("[data-test=relations-crumb]")!.textContent, "card-42");
  assert.equal(findAll("[data-test=relations-edge]").length, 1, "a single line, to card-42");
  click(find("[data-test=relations-crumb]"));
  assert.deepEqual(emitted.recentre!.at(-1), ["assignment:1"]);
});

test("a delegation at the centre has a « ↖ remonter » on its owner, which goes up and asks for nothing else; the handler has none", async () => {
  const { find, emitted } = await mount(Relations, { relations: card(2), centre: "assignment:3", selected: null });
  const up = find("[data-test=relations-up]")!;
  assert.equal(up.closest("[data-slot=top]")!.getAttribute("data-key"), "assignment:1");
  click(up);
  assert.equal(emitted.up!.length, 1);
  assert.equal(emitted.select, undefined, "the click on the badge is not a click on the bubble");
  const root = await mount(Relations, { relations: card(2), centre: "assignment:1", selected: null });
  assert.equal(root.find("[data-test=relations-up]"), null);
});

test("the handler's breadcrumb is itself alone, not a button", async () => {
  const { find, findAll } = await mount(Relations, { relations: card(2), centre: "assignment:1", selected: null });
  assert.equal(findAll("[data-test=relations-crumb]").length, 0);
  assert.equal(find("[aria-current=location]")!.textContent, "card-42");
});

test("the legend names the roles present and what the drawing means", async () => {
  const { findAll, find } = await mount(Relations, { relations: card(3), centre: "assignment:1", selected: null });
  assert.deepEqual(findAll("[data-test=relations-legend-role]").map((e) => e.textContent), ["card-handler", "Directeur", "architect", "reviewer"]);
  assert.match(find("[data-test=relations-legend]")!.textContent!, /ordre d'entrée.*aire = coût.*trait = volume.*dépôt.*actif.*fait/);
});

test("the focus follows the centre when it moves from inside the view, and is not taken from elsewhere", async () => {
  const { find, set, unmount } = await mount(Relations, { relations: card(2), centre: "assignment:1", selected: null });
  (nodes(find, "assignment:2") as unknown as HTMLElement).focus();
  assert.equal(document.activeElement, nodes(find, "assignment:2"));
  await set({ centre: "assignment:2" });
  assert.equal(document.activeElement, nodes(find, "assignment:2"), "the new centre has the focus");
  await set({ centre: "assignment:1" });
  assert.equal(document.activeElement, nodes(find, "assignment:1"), "going up: the old centre's owner");
  const outside = document.createElement("input");
  document.body.append(outside); outside.focus();
  await set({ centre: "assignment:3" });
  assert.equal(document.activeElement, outside);
  outside.remove(); unmount();
});

test("the keyboard walks the bubbles with Tab, and Space opens the exchange", async () => {
  const { find, emitted } = await mount(Relations, { relations: card(1), centre: "assignment:1", selected: null });
  const bubble = nodes(find, "assignment:2")!;
  assert.equal(bubble.getAttribute("tabindex"), "0");
  assert.equal(bubble.getAttribute("role"), "button");
  bubble.dispatchEvent(new KeyboardEvent("keydown", { key: " ", bubbles: true }));
  assert.equal(emitted.select!.at(-1)![0], "assignment:2");
});

test("a bubble has a tooltip and a full aria-label", async () => {
  const { find } = await mount(Relations, { relations: card(2), centre: "assignment:1", selected: null });
  const bubble = nodes(find, "assignment:3")!;
  assert.match(bubble.querySelector("title")!.textContent!, /d2/);
  assert.match(bubble.getAttribute("aria-label")!, /d2, entré n° 2, fait, ↓1 ↑0\. Espace : l'échange/);
});

test("the chosen exchange stands out and the others fall back", async () => {
  const { find, set } = await mount(Relations, { relations: card(3), centre: "assignment:1", selected: null });
  assert.equal(find("[data-dim]"), null);
  await set({ selected: "assignment:3" });
  assert.equal(nodes(find, "assignment:3")!.getAttribute("data-dim"), null);
  assert.equal(nodes(find, "assignment:1")!.getAttribute("data-dim"), null, "the centre stays");
  assert.equal(nodes(find, "assignment:2")!.getAttribute("data-dim"), "true");
  assert.equal(find("[data-test=relations-edge][data-key='assignment:3']")!.getAttribute("data-selected"), "true");
});

test("a card that has asked no one says so, and draws only the Director and itself", async () => {
  const r = card(0);
  const { find, findAll } = await mount(Relations, { relations: r, centre: "assignment:1", selected: null });
  assert.match(find("[data-test=relations-note]")!.textContent!, /card-42 n'a encore sollicité personne : les relations apparaîtront à sa première délégation/);
  assert.equal(findAll("[data-test=relations-node]").length, 2);
});

// ---------------------------------------------------------------- tools and skills

const ring = (find: (s: string) => Element | null, who: string, kind: string) => find(`[data-test=relations-ring][data-who="${who}"][data-kind=${kind}]`);
const all = { "assignment:1": servers(), "assignment:3": instruments({ party: "assignment:3", skills: [] }) };

test("the centre has three rings, Tools, Skills and MCP, with what they hold; the agents are drawn before the tools are read", async () => {
  const { find, findAll } = await mount(Relations, { relations: card(2), centre: "assignment:1", selected: null, instruments: {} });
  assert.equal(findAll("[data-test=relations-node]").length, 4, "the agents do not wait for the tools");
  assert.match(ring(find, "assignment:1", "tools")!.textContent!, /Outils.*se lit…/);
  const read = await mount(Relations, { relations: card(2), centre: "assignment:1", selected: null, instruments: all });
  assert.match(ring(read.find, "assignment:1", "tools")!.textContent!, /Outils.*2 outils · 7 appels/);
  assert.match(ring(read.find, "assignment:1", "skills")!.textContent!, /Skills.*1 skill · 2 activations/);
  assert.match(ring(read.find, "assignment:1", "mcp")!.textContent!, /MCP.*7 appels · 2 serveurs · 1 en échec/);
  assert.match(ring(find, "assignment:1", "mcp")!.textContent!, /MCP.*se lit…/);
  assert.equal(read.findAll("[data-test=relations-ring][data-mini]:not([data-kind=artifacts])").length, 0, "no mini instrument ring until an agent is chosen");
});

test("the MCP ring is drawn on a delegate only when it is chosen, empty states told apart, and in dashes when unreadable", async () => {
  const none = await mount(Relations, { relations: card(3), centre: "assignment:1", selected: null, instruments: all });
  assert.equal(ring(none.find, "assignment:3", "mcp"), null);
  const { find } = await mount(Relations, { relations: card(3), centre: "assignment:1", selected: "assignment:3", instruments: all });
  assert.equal(ring(find, "assignment:3", "mcp")!.getAttribute("data-mini"), "true");
  assert.match(ring(find, "assignment:3", "mcp")!.textContent!, /MCP.*aucun/);
  const unread = await mount(Relations, { relations: card(2), centre: "assignment:1", selected: null, instruments: { "assignment:1": instruments({ mcp: "unreadable" }) } });
  assert.equal(ring(unread.find, "assignment:1", "mcp")!.getAttribute("data-unread"), "true");
  assert.match(ring(unread.find, "assignment:1", "mcp")!.textContent!, /MCP illisibles/);
  const unused = await mount(Relations, { relations: card(2), centre: "assignment:1", selected: null, instruments: { "assignment:1": instruments({ mcp: "unused" }) } });
  assert.match(ring(unused.find, "assignment:1", "mcp")!.textContent!, /aucun appel/);
});

test("an open MCP ring lists the servers then their tools: a server never called is grey, a failing one is bad", async () => {
  const { find, findAll } = await mount(Relations, { relations: card(2), centre: "assignment:1", selected: null, instruments: all, open: { who: "assignment:1", kind: "mcp" } });
  assert.equal(find("[data-test=relations-colhead]")!.textContent, "MCP DE CARD-42");
  assert.deepEqual(findAll("[data-test=relations-pill]").map((e) => e.getAttribute("data-row")), [
    "srv:github", "srv:github:get_pull_request", "srv:github:create_pull_request", "srv:sentry", "srv:sentry:search", "srv:linear",
  ]);
  assert.equal(find(`[data-row="srv:linear"]`)!.getAttribute("data-tone"), "unused");
  assert.equal(find(`[data-row="srv:sentry"]`)!.getAttribute("data-tone"), "bad");
  assert.equal(find(`[data-row="srv:github"]`)!.getAttribute("data-tone"), null);
  assert.match(find(`[data-row="srv:linear"]`)!.textContent!, /linear · non utilisé/);
});

test("replaying an untimed trace, the MCP ring says its total is final", async () => {
  const { find } = await mount(Relations, { relations: card(2), centre: "assignment:1", selected: null, at: Date.parse(T(1)), instruments: { "assignment:1": servers({ mcp_timed: false }) } });
  assert.match(ring(find, "assignment:1", "mcp")!.textContent!, /MCP : total final/);
});

test("a click on a ring asks to unfold it, and to fold it when it is the one open; Enter and Space do the same", async () => {
  const { find, emitted, set } = await mount(Relations, { relations: card(2), centre: "assignment:1", selected: null, instruments: all, open: null });
  click(ring(find, "assignment:1", "tools"));
  key(ring(find, "assignment:1", "skills"), "Enter");
  await set({ open: { who: "assignment:1", kind: "tools" } });
  click(ring(find, "assignment:1", "tools"));
  key(ring(find, "assignment:1", "tools"), " ");
  assert.deepEqual(emitted.unfold!.map((a) => a[0]), [{ who: "assignment:1", kind: "tools" }, { who: "assignment:1", kind: "skills" }, null, null]);
});

test("an agent that is chosen shows its two mini rings, clickable even when empty, and a click does not choose another exchange", async () => {
  const { find, emitted } = await mount(Relations, { relations: card(3), centre: "assignment:1", selected: "assignment:3", instruments: all });
  const skills = ring(find, "assignment:3", "skills")!;
  assert.equal(skills.getAttribute("data-mini"), "true");
  assert.equal(skills.getAttribute("data-empty"), "true");
  assert.match(skills.textContent!, /Skills.*aucun/);
  click(skills);
  click(ring(find, "assignment:3", "tools"));
  assert.deepEqual(emitted.unfold!.map((a) => a[0]), [{ who: "assignment:3", kind: "skills" }, { who: "assignment:3", kind: "tools" }]);
  assert.equal(emitted.select, undefined);
});

test("the label of a ring is where the layout says, and the chosen delegate's own label moves inside the star on a ground", async () => {
  const layout = cardRelationsLayout(card(3), "assignment:1", 0, "assignment:3");
  const { find, findAll } = await mount(Relations, { relations: card(3), centre: "assignment:1", selected: "assignment:3", instruments: all });
  for (const g of layout.rings.filter((x) => x.mini)) {
    const text = ring(find, g.who, g.kind)!.querySelector("text")!;
    assert.equal(text.getAttribute("text-anchor"), g.label.anchor, `${g.who} ${g.kind}`);
    assert.equal(Number(text.getAttribute("x")), Number(g.label.dx.toFixed(1)));
  }
  const inside = findAll("[data-test=relations-label-inside]");
  assert.equal(inside.length, 1, "one label moved inside");
  assert.ok(nodes(find, "assignment:3")!.contains(inside[0]!));
  const none = await mount(Relations, { relations: card(3), centre: "assignment:1", selected: null, instruments: all });
  assert.equal(none.findAll("[data-test=relations-label-inside]").length, 0);
});

test("an open ring unfolds a column on the left: a pill per tool, a pill per command under Bash, a click on a pill asks for it", async () => {
  const { find, findAll, emitted } = await mount(Relations, { relations: card(2), centre: "assignment:1", selected: null, instruments: all, open: { who: "assignment:1", kind: "tools" }, pill: null });
  assert.equal(ring(find, "assignment:1", "tools")!.getAttribute("aria-expanded"), "true");
  assert.equal(ring(find, "assignment:1", "skills")!.getAttribute("aria-expanded"), "false");
  assert.deepEqual(findAll("[data-test=relations-pill]").map((p) => p.getAttribute("data-row")), ["tool:Bash", "cmd:sed", "cmd:grep", "tool:Read"]);
  assert.equal(find("[data-test=relations-pill][data-row='cmd:sed']")!.getAttribute("data-sub"), "true");
  click(find("[data-test=relations-pill][data-row='cmd:sed']"));
  assert.deepEqual(emitted.pill!.map((a) => a[0]), ["cmd:sed"]);
});

test("a pill that is chosen is marked, and a second click lets it go; a ring with nothing in it says so in the column", async () => {
  const { find, emitted } = await mount(Relations, { relations: card(2), centre: "assignment:1", selected: null, instruments: all, open: { who: "assignment:1", kind: "tools" }, pill: "tool:Read" });
  assert.equal(find("[data-test=relations-pill][data-row='tool:Read']")!.getAttribute("data-selected"), "true");
  click(find("[data-test=relations-pill][data-row='tool:Read']"));
  assert.deepEqual(emitted.pill!.map((a) => a[0]), [null]);
  const none = await mount(Relations, { relations: card(3), centre: "assignment:1", selected: "assignment:3", instruments: all, open: { who: "assignment:3", kind: "skills" } });
  assert.equal(none.find("[data-test=relations-pill-empty]")!.textContent, "aucun skill activé par d2");
});

test("Escape goes by notches: the pill, then the ring, then the chosen agent, and only then up", async () => {
  const props = { relations: card(2), centre: "assignment:1", selected: "assignment:2", instruments: all, open: { who: "assignment:2", kind: "tools" }, pill: "tool:Read" };
  const { find, emitted, set } = await mount(Relations, props);
  const esc = () => key(nodes(find, "assignment:2"), "Escape");
  esc();
  assert.deepEqual([emitted.pill!.length, emitted.unfold, emitted.select, emitted.up], [1, undefined, undefined, undefined]);
  await set({ pill: null });
  esc();
  assert.deepEqual([emitted.unfold!.map((a) => a[0]), emitted.select, emitted.up], [[null], undefined, undefined]);
  await set({ open: null });
  esc();
  assert.deepEqual([emitted.select!.map((a) => a[0]), emitted.up], [[null], undefined]);
  await set({ selected: null });
  esc();
  assert.equal(emitted.up!.length, 1);
});

const shownR = (find: (s: string) => Element | null, key: string) => nodes(find, key)!.getAttribute("transform");

test("a newcomer grows from nothing and the others slide to their new place; under reduced motion everything lands at once and nothing is drawn but a still mark", async () => {
  const frames: ((t: number) => void)[] = [];
  globalThis.requestAnimationFrame = ((f: (t: number) => void) => frames.push(f)) as never;
  globalThis.cancelAnimationFrame = (() => {}) as never;
  const { find, set } = await mount(Relations, { relations: card(6), centre: "assignment:1", selected: null, reduced: false });
  const before = shownR(find, "assignment:3");
  await set({ relations: card(7) });
  assert.equal(nodes(find, "assignment:8")!.querySelector(".card-rel__disc")!.getAttribute("r"), "0", "the newcomer starts from nothing");
  assert.equal(shownR(find, "assignment:3"), before, "the others have not moved yet");
  for (let t = 0; t < 40 && frames.length; t++) { const f = frames.splice(0); f.forEach((g) => g(16 * (t + 1))); await new Promise((r) => setTimeout(r)); }
  assert.ok(Number(nodes(find, "assignment:8")!.querySelector(".card-rel__disc")!.getAttribute("r")) > 10, "it has grown");
  assert.notEqual(shownR(find, "assignment:3"), before, "the others have closed up");
  assert.equal(frames.length, 0, "at rest, nothing waits for a frame");
});

test("reduced: no glide at all, a newcomer is at its place at once", async () => {
  const frames: unknown[] = [];
  globalThis.requestAnimationFrame = ((f: unknown) => frames.push(f)) as never;
  const { find, set } = await mount(Relations, { relations: card(6), centre: "assignment:1", selected: null, reduced: true });
  const before = shownR(find, "assignment:3");
  await set({ relations: card(7) });
  assert.ok(Number(nodes(find, "assignment:8")!.querySelector(".card-rel__disc")!.getAttribute("r")) > 10);
  assert.notEqual(shownR(find, "assignment:3"), before, "already in its new place");
  assert.equal(frames.length, 0);
});

test("a run begun between two times sends a spark from who set it off, then a wave from the bubble; reduced, a fixed ring in their place", async () => {
  const frames: ((t: number) => void)[] = [];
  globalThis.requestAnimationFrame = ((f: (t: number) => void) => frames.push(f)) as never;
  globalThis.cancelAnimationFrame = (() => {}) as never;
  const T0 = Date.parse(T(0)), run = (r: ReturnType<typeof card>) => { r.parties[2]!.runs = [{ session: "s", n: 1, status: "running", started_at: T(5), ended_at: null, by: "assignment:1" }] as never; return r; };
  const { find, set } = await mount(Relations, { relations: run(card(2)), centre: "assignment:1", selected: null, at: T0, reduced: false });
  assert.equal(!!find("[data-test=relations-spark]"), false, "nothing yet");
  await set({ at: Date.parse(T(6)) });
  const run1 = async (t: number) => { frames.splice(0).forEach((g) => g(t)); await set({}); };
  await run1(1000);
  await run1(1200);
  assert.equal(!!find("[data-test=relations-spark]"), true, "the spark is on its way");
  await run1(2600);
  assert.equal(!!find("[data-test=relations-spark]"), false, "then it is gone");
  assert.equal(frames.length, 0, "and nothing waits for a frame");
  await set({ at: Date.parse(T(4)) });
  await run1(3000);
  assert.equal(!!find("[data-test=relations-spark]"), false, "going back sends nothing");
  const still = await mount(Relations, { relations: run(card(2)), centre: "assignment:1", selected: null, at: T0, reduced: true });
  await still.set({ at: Date.parse(T(6)) });
  assert.equal(!!still.find("[data-test=relations-spark]"), false);
  assert.equal(!!still.find("[data-test=relations-flash]"), true, "a fixed ring instead");
});


// ---------------------------------------------------------------- artifacts

/** card(2) where the handler has deposited a Spec (v3, twice) and a Code (v1); d2 (assignment:3) nothing. */
function deposited() {
  const r = card(2);
  r.messages.push(deposit("j1", "assignment:1", "spec", 2, 3), deposit("j2", "assignment:1", "code", 1, 4), deposit("j3", "assignment:1", "spec", 3, 5));
  (r.parties[1] as unknown as { artifacts: unknown[] }).artifacts = [artifact("spec", 3, ["j1", "j3"]), artifact("code", 1, ["j2"])];
  return r;
}

test("every mission bubble has an Artefacts ring, even before anything is deposited, which says none; the Director has none", async () => {
  const { find, findAll } = await mount(Relations, { relations: card(2), centre: "assignment:1", selected: null, instruments: {} });
  assert.deepEqual(findAll("[data-test=relations-ring][data-kind=artifacts]").map((e) => e.getAttribute("data-who")), ["assignment:1", "assignment:2", "assignment:3"]);
  assert.match(ring(find, "assignment:1", "artifacts")!.textContent!, /Artefacts.*aucun/);
  assert.equal(ring(find, "assignment:1", "artifacts")!.getAttribute("data-empty"), "true");
});

test("the ring says what is deposited, and unfolded, a pill per type with its version; a click on a pill asks for the type's tab", async () => {
  const closed = await mount(Relations, { relations: deposited(), centre: "assignment:1", selected: null, instruments: {} });
  assert.match(ring(closed.find, "assignment:1", "artifacts")!.textContent!, /Artefacts.*2 types · 3 dépôts/);
  click(ring(closed.find, "assignment:1", "artifacts"));
  assert.deepEqual(closed.emitted.unfold!.map((a) => a[0]), [{ who: "assignment:1", kind: "artifacts" }]);
  const { findAll, emitted } = await mount(Relations, { relations: deposited(), centre: "assignment:1", selected: null, instruments: {}, open: { who: "assignment:1", kind: "artifacts" } });
  assert.deepEqual(findAll("[data-test=relations-pill]").map((p) => [p.getAttribute("data-row"), p.textContent!.replace(/\s+/g, " ").trim()]), [["art:spec", "Spec v32"], ["art:code", "Code v11"]]);
  click(findAll("[data-test=relations-pill]")[1]!);
  assert.deepEqual(emitted.artifact!.map((a) => a[0]), ["code"]);
  assert.equal(emitted.pill, undefined, "it is not a pill of the instruments");
});

test("a deposit that shows up between two readings sends a dot from the bubble to its ring, then the number goes up; the first reading plays nothing", async () => {
  const frames: ((t: number) => void)[] = [];
  globalThis.requestAnimationFrame = ((f: (t: number) => void) => frames.push(f)) as never;
  globalThis.cancelAnimationFrame = (() => {}) as never;
  const more = deposited();
  more.messages.push(deposit("j4", "assignment:1", "spec", 4, 9));
  (more.parties[1] as unknown as { artifacts: { version: number; deposits: string[] }[] }).artifacts[0]!.version = 4;
  (more.parties[1] as unknown as { artifacts: { version: number; deposits: string[] }[] }).artifacts[0]!.deposits.push("j4");
  const { find, set } = await mount(Relations, { relations: deposited(), centre: "assignment:1", selected: null, instruments: {}, reduced: false });
  assert.equal(!!find("[data-test=relations-deposit]"), false, "the first reading plays nothing");
  assert.equal(frames.length, 0);
  await set({ relations: more });
  const run1 = async (t: number) => { frames.splice(0).forEach((g) => g(t)); await set({}); };
  await run1(1000);
  await run1(1300);
  assert.equal(!!find("[data-test=relations-deposit]"), true, "the dot is on its way");
  assert.match(ring(find, "assignment:1", "artifacts")!.textContent!, /3 dépôts/, "the number waits for the dot");
  await run1(1800);
  await run1(4000);
  assert.equal(!!find("[data-test=relations-deposit]"), false, "then it is gone");
  assert.match(ring(find, "assignment:1", "artifacts")!.textContent!, /4 dépôts/);
  assert.equal(frames.length, 0, "and nothing waits for a frame");
  await set({ relations: more });
  assert.equal(!!find("[data-test=relations-deposit]"), false, "the same reading again plays nothing");
});

test("in a replay the dot plays when the cursor crosses a deposit going forward, not going back; reduced, the ring flashes and no dot moves", async () => {
  const frames: ((t: number) => void)[] = [];
  globalThis.requestAnimationFrame = ((f: (t: number) => void) => frames.push(f)) as never;
  globalThis.cancelAnimationFrame = (() => {}) as never;
  const r = deposited(), T0 = Date.parse(T(0));
  const { find, set } = await mount(Relations, { relations: r, centre: "assignment:1", selected: null, at: T0, reduced: false });
  await set({ at: Date.parse(T(3)) + 1000 });
  frames.splice(0).forEach((g) => g(1000)); await set({});
  frames.splice(0).forEach((g) => g(1200)); await set({});
  assert.equal(!!find("[data-test=relations-deposit]"), true, "10:03 is crossed");
  await set({ at: T0 });
  frames.splice(0).forEach((g) => g(5000)); await set({});
  frames.splice(0).forEach((g) => g(9000)); await set({});
  assert.equal(!!find("[data-test=relations-deposit]"), false, "going back plays nothing");
  const still = await mount(Relations, { relations: r, centre: "assignment:1", selected: null, at: T0, reduced: true });
  await still.set({ at: Date.parse(T(3)) + 1000 });
  assert.equal(!!still.find("[data-test=relations-deposit]"), false, "no dot");
  assert.equal(!!still.find("[data-test=relations-deposit-flash]"), true, "the ring flashes");
  const flash = still.find("[data-test=relations-deposit-flash]")!, ring = still.find("[data-kind=artifacts][data-who='assignment:1']")!;
  assert.match(ring.getAttribute("transform")!, /translate\(-226\.9[0-9]* 131(\.0[0-9]*)?\)/, "the ring is at 8 o'clock");
  assert.ok(Math.abs(Number(flash.getAttribute("cx")) + 226.9) < 0.2 && Math.abs(Number(flash.getAttribute("cy")) - 131) < 0.2, "the flash is on the ring");
});


// ---- a party of several missions: one stacked bubble

/** d1 is one party of two missions over 5 sessions (the newer one runs); d2 is the same agent's party under another parent, d3 a plain one. */
function stacked() {
  const r = card(3);
  Object.assign(r.parties[2]!, { sessions: 5, agent: "architect", also: ["assignment:4"], missions: [mission("assignment:2", "d1", [{ at: T(5), state: "running" }, { at: T(12), state: "done" }]), mission("assignment:9", "d1-bis", [{ at: T(20), state: "running" }])], states: [{ at: T(5), state: "running" }, { at: T(12), state: "done" }, { at: T(20), state: "running" }] });
  Object.assign(r.parties[4]!, { owner: "assignment:3", owner_name: "d2", also: ["assignment:2"] });
  return r;
}

test("a party of several missions is one stacked bubble, with its badge and the count of its missions that run", async () => {
  const { find, findAll } = await mount(Relations, { relations: stacked(), centre: "assignment:1", selected: null });
  const node = nodes(find, "assignment:2")!;
  assert.equal(node.querySelector("[data-test=relations-sessions]")!.textContent, "2 missions · 5 sessions");
  assert.equal(node.querySelectorAll(".card-rel__ghost").length, 1, "one shadow of disc per mission more");
  assert.match(node.textContent!, /● 1 en cours/);
  assert.equal(nodes(find, "assignment:3")!.querySelectorAll(".card-rel__ghost").length, 0);
  assert.equal(findAll("[data-test=relations-node]").length, 5, "d1 is one bubble, whatever its missions");
});

test("the tooltip of an agent that also works under another parent says under whom", async () => {
  const { find } = await mount(Relations, { relations: stacked(), centre: "assignment:1", selected: null });
  assert.match(nodes(find, "assignment:2")!.querySelector("title")!.textContent!, /aussi sous d2/);
  assert.doesNotMatch(nodes(find, "assignment:3")!.querySelector("title")!.textContent!, /aussi sous/);
});

test("the running count follows the cursor in the replay", async () => {
  const r = stacked();
  const shown = async (min: number) => nodes((await mount(Relations, { relations: cardRelationsAtFor(r, min), centre: "assignment:1", selected: null, at: Date.parse(T(min)) })).find, "assignment:2")!.textContent!;
  assert.match(await shown(8), /● 1 en cours/);
  assert.doesNotMatch(await shown(15), /en cours/, "at 10:15 both missions are over");
  assert.match(await shown(25), /● 1 en cours/);
});

test("an exchange with a contact beyond the handler is a dashed warn line with a pill that says so; the others have none", async () => {
  const r = card(2);
  r.messages.push(message("m9", "assignment:1", "assignment:3", { lateral: true }) as never);
  Object.assign(r.exchanges[2]!, { lateral: 1 });
  const { find, findAll, emitted } = await mount(Relations, { relations: r, centre: "assignment:1", selected: null });
  const edge = (k: string) => find(`[data-test=relations-edge][data-key="${k}"]`)!;
  assert.equal(edge("assignment:3").getAttribute("data-lateral"), "true");
  assert.equal(edge("assignment:2").getAttribute("data-lateral"), null);
  assert.deepEqual(findAll("[data-test=relations-offhandler] text").map((e) => e.textContent), ["hors handler"]);
  click(find("[data-test=relations-offhandler]"));
  assert.deepEqual(emitted.select, [["assignment:3"]]);
});

test("nothing says off-handler when no exchange has a contact beyond the handler", async () => {
  const { find } = await mount(Relations, { relations: card(2), centre: "assignment:1", selected: null });
  assert.equal(find("[data-test=relations-offhandler]"), null);
  assert.equal(find("[data-lateral]"), null);
});

test("Shift+click or Shift+Enter on a bubble asks to join its conversation, with no choice and no centre; the Director has none", async () => {
  const r = card(3);
  r.parties.slice(2, 4).forEach((p, i) => { p.runs = [{ session: `s${i + 2}`, n: 1, status: "done", started_at: T(5), ended_at: T(9) }] as never; });
  const { find, emitted } = await mount(Relations, { relations: r, centre: "assignment:1", selected: null });
  nodes(find, "assignment:2")!.dispatchEvent(new MouseEvent("click", { bubbles: true, shiftKey: true }));
  key(nodes(find, "assignment:3"), "Enter", { shiftKey: true });
  key(nodes(find, "assignment:4"), "Enter", { shiftKey: true });   // no run: nothing
  nodes(find, "director")!.dispatchEvent(new MouseEvent("click", { bubbles: true, shiftKey: true }));
  key(nodes(find, "director"), "Enter", { shiftKey: true });
  assert.deepEqual(emitted.join!.map((a) => a[0]), ["assignment:2", "assignment:3"]);
  assert.equal(emitted.select, undefined);
  assert.equal(emitted.recentre, undefined);
});

test("the bubble of the joined party is marked; Escape closes the conversation before anything else; the focus goes back to its bubble", async () => {
  const r = card(3);
  const { find, findAll, emitted, set } = await mount(Relations, { relations: r, centre: "assignment:1", selected: "assignment:2", joined: "assignment:2" });
  assert.deepEqual(findAll("[data-joined]").map((e) => e.getAttribute("data-key")), ["assignment:2"]);
  key(nodes(find, "assignment:2"), "Escape");
  assert.deepEqual(emitted.join!.map((a) => a[0]), [null]);
  assert.equal(emitted.select, undefined);
  (document.activeElement as HTMLElement | null)?.blur();
  await set({ joined: null });
  await new Promise((done) => setTimeout(done, 0));
  assert.equal(document.activeElement, nodes(find, "assignment:2"));
});

test("Shift+mousedown on a bubble is refused so that no selection extends; a plain one is not", async () => {
  const { find } = await mount(Relations, { relations: card(2), centre: "assignment:1", selected: null });
  const down = (shiftKey: boolean) => { const e = new MouseEvent("mousedown", { bubbles: true, cancelable: true, shiftKey }); nodes(find, "assignment:2")!.dispatchEvent(e); return e.defaultPrevented; };
  assert.equal(down(true), true);
  assert.equal(down(false), false);
});

test("the line of keys names the shift gesture", async () => {
  const { find } = await mount(Relations, { relations: card(3), centre: "assignment:1", selected: null });
  assert.match(find(".card-rel__keys")!.textContent!.replace(/\s+/g, " "), /remonter · ⇧ clic \/ ⇧ Entrée sa conversation$/);
});


test("a pale guide circle lies under everything, centred on the centre, out of reach of the mouse, the keyboard and a screen reader", async () => {
  const { find, set, emitted } = await mount(Relations, { relations: card(3), centre: "assignment:1", selected: null });
  const guide = find("[data-test=relations-guide]")!;
  assert.ok(guide);
  assert.equal(find("svg")!.firstElementChild, guide, "drawn first, so under the lines, rings and bubbles");
  for (const [k, v] of [["cx", "0"], ["cy", "0"], ["r", "262"], ["aria-hidden", "true"]] as [string, string][]) assert.equal(guide.getAttribute(k), v, k);
  assert.equal(guide.hasAttribute("tabindex"), false);
  assert.equal(guide.hasAttribute("role"), false);
  const before = Object.keys(emitted).length;
  click(guide);
  assert.equal(Object.keys(emitted).length, before, "a click emits nothing");
  await set({ centre: "assignment:3" });
  const again = find("[data-test=relations-guide]")!;
  assert.equal(find("svg")!.firstElementChild, again);
  for (const [k, v] of [["cx", "0"], ["cy", "0"], ["r", "262"]] as [string, string][]) assert.equal(again.getAttribute(k), v, k);
});

// ---- card 209 T3: a steward on the star

const { stewarded } = relationsFixture;
const tipOf = (find: (s: string) => Element | null, key: string) => nodes(find, key)!.querySelector("title")!.textContent!;

test("a steward's line has the post tag in its role's tone, a whole title, and neither data-lateral nor the off-handler pill; it is dashed only while it runs", async () => {
  const { find, findAll } = await mount(Relations, { relations: stewarded(), centre: "assignment:1", selected: null });
  const edge = find(`[data-test=relations-edge][data-key="assignment:9"]`)!;
  const tag = edge.querySelector("[data-test=relations-post]")!;
  assert.ok(tag, "the post tag is on the line");
  assert.equal(tag.textContent!.trim().replace(/steward · landing.*/, "steward · landing"), "steward · landing");
  assert.equal(tag.getAttribute("data-post"), "true");
  assert.equal(tag.querySelector("title")!.textContent, "steward · landing");
  assert.equal(edge.getAttribute("data-lateral"), null);
  assert.equal(edge.getAttribute("data-live"), null);
  assert.equal(findAll("[data-test=relations-offhandler]").length, 0);
  const running = stewarded({ states: [{ at: T(2), state: "running" }] });
  const live = await mount(Relations, { relations: running, centre: "assignment:1", selected: null });
  assert.equal(live.find(`[data-test=relations-edge][data-key="assignment:9"]`)!.getAttribute("data-live"), "true");
});

test("a long post name is cut on the tag and whole in its title", async () => {
  const { find } = await mount(Relations, { relations: stewarded({ post_name: "a-state-of-24-characters" }), centre: "assignment:1", selected: null });
  const tag = find("[data-test=relations-post]")!;
  assert.match(tag.querySelector("text")!.textContent!, /^steward · a-state-of-24-cha…$/);
  assert.equal(tag.querySelector("title")!.textContent, "steward · a-state-of-24-characters");
});

test("a line to a session with no card keeps the off-handler pill, in the warn tone, with no post tag (criterion 3)", async () => {
  const r = card(1);
  r.parties.push(relationsFixture.party("session:x", { kind: "other", name: "x", depth: 0, cost_usd: 0, states: [] }) as never);
  r.exchanges.push({ ...relationsFixture.exchange("session:x", "assignment:1", ["m1"]), lateral: 1 } as never);
  const { find, findAll } = await mount(Relations, { relations: r, centre: "assignment:1", selected: null });
  assert.deepEqual(findAll("[data-test=relations-offhandler] text").map((e) => e.textContent), ["hors handler"]);
  assert.equal(find("[data-test=relations-offhandler]")!.getAttribute("data-post"), null);
  assert.equal(find("[data-test=relations-post]"), null);
});

test("a steward's tooltip is a delegation's plus its post and « hors coût de la carte »; a mission's has neither", async () => {
  const { find } = await mount(Relations, { relations: stewarded(), centre: "assignment:1", selected: null });
  const tip = tipOf(find, "assignment:9");
  assert.match(tip, /steward du board · landing/);
  assert.match(tip, /hors coût de la carte/);
  assert.match(tip, /lander\nSchubert\n/);
  assert.match(nodes(find, "assignment:9")!.getAttribute("aria-label")!, /steward du board · landing/);
  assert.doesNotMatch(tipOf(find, "assignment:2"), /steward|hors coût/);
});

test("the legend names the steward and shows the « steward · poste » pill, only with a steward around", async () => {
  const withSteward = await mount(Relations, { relations: stewarded(), centre: "assignment:1", selected: null });
  assert.ok(withSteward.findAll("[data-test=relations-legend-role]").some((e) => e.textContent!.trim() === "Schubert · lander"));
  assert.equal(withSteward.findAll("[data-test=relations-legend-post]").map((e) => e.textContent!.trim()).join(), "steward · poste");
  const without = await mount(Relations, { relations: card(2), centre: "assignment:1", selected: null });
  assert.equal(without.find("[data-test=relations-legend-post]"), null);
});
