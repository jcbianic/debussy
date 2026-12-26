// The region of a lot's head (card 598) on the fake gateway: its name, state and goal, and the Director's three gestures (land after a confirmation, reopen, change the goal), then the board's read again.
import { mock, test } from "node:test";
import assert from "node:assert/strict";
import { nextTick } from "vue";
import { mount } from "../../../../../test/mount.ts";
import { gateway, ledOnceGone, settle, startEach, tick } from "../../../../../test/composable.ts";
import { nuxt } from "../../../../../test/nuxt.ts";
import LotRegion from "./LotRegion.vue";

startEach(import.meta.url);

const clock = () => Date.parse("2026-12-22T14:33:00Z");

type L = { name: string; goal: string; state: string; cards: number };
const lot = (name: string, state = "open", goal = "", cards = 0): L => ({ name, goal, state, cards });
let lots: L[] = [];
const serve = (initial: L[], lots_meaning = "") => {
  lots = initial;
  gateway.on("GET /api/boards/flux", () => ({ board: { id: "flux", name: "Flux", lots, lots_meaning }, clones: [] }));
  gateway.on("PUT /api/boards/flux/lots", ({ body }: { body: { name: string; goal?: string; state?: "open" | "landed" | "abandoned" } }) => {
    lots = lots.map((l) => (l.name === body.name ? { ...l, ...(body.goal !== undefined ? { goal: body.goal } : {}), ...(body.state !== undefined ? { state: body.state } : {}) } : l));
    return { board: "flux", lots };
  });
};
const text = (e: Element | null) => e!.textContent!.replace(/\s+/g, " ").trim();
const click = async (find: (s: string) => Element | null, sel: string) => { (find(`[data-test=${sel}]`) as HTMLButtonElement).click(); await nextTick(); };

test("598:C3 it shows the name, the goal, the state and the number of cards of the lot", async () => {
  serve([lot("1.9.0", "open", "Les lots, de bout en bout", 4)]);
  const { find } = await mount(LotRegion, { clock, board: "flux", lot: "1.9.0" });
  await settle();
  assert.equal(text(find("[data-test=lot-name]")), "1.9.0");
  assert.match(text(find("[data-test=lot-goal]")), /Les lots, de bout en bout/);
  assert.match(text(find("[data-test=lot-state]")), /ouvert/i);
});

test("598:C3 landing asks first; confirmed it sends PUT {name, state: 'landed'} and the head reads landed", async () => {
  serve([lot("1.9.0")]);
  const { find } = await mount(LotRegion, { clock, board: "flux", lot: "1.9.0" });
  await settle();
  await click(find, "lot-land");
  assert.equal(gateway.to("PUT /api/boards/flux/lots").length, 0);
  assert.ok(find("[data-test=lot-land-confirm]"));
  await click(find, "lot-land-confirm");
  await settle();
  assert.deepEqual(gateway.to("PUT /api/boards/flux/lots").map((c) => c.body), [{ name: "1.9.0", state: "landed" }]);
  assert.match(text(find("[data-test=lot-state]")), /atterri/i);
  assert.equal(find("[data-test=lot-land-confirm]"), null);
});

const active = () => document.activeElement?.getAttribute("data-test");
const puts = () => gateway.to("PUT /api/boards/flux/lots").map((c) => c.body);

test("647:C5 abandoning asks first, with « Annuler » focused; cancelled, by the button or Escape, nothing is sent and the focus goes back", async () => {
  serve([lot("1.9.0")]);
  const { find } = await mount(LotRegion, { clock, board: "flux", lot: "1.9.0" });
  await settle();
  await click(find, "lot-abandon");
  await settle();
  assert.equal(text(find("[data-test=lot-abandon-ask] .board-lothead__asked")), "Abandonner le lot 1.9.0 ? Ses cartes y restent et celles en cours continuent ; vous pourrez le rouvrir.");
  assert.equal(active(), "lot-abandon-cancel");
  await click(find, "lot-abandon-cancel");
  await settle();
  assert.equal(find("[data-test=lot-abandon-ask]"), null);
  assert.equal(active(), "lot-abandon");
  await click(find, "lot-abandon");
  await settle();
  document.activeElement!.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true, cancelable: true }));
  await settle();
  assert.equal(find("[data-test=lot-abandon-ask]"), null);
  assert.equal(active(), "lot-abandon");
  assert.deepEqual(puts(), []);
});

test("647:C5 confirmed it sends {name, state: 'abandoned'}, the page says « abandonné », and the focus goes to « Rouvrir »; reopened, to « Abandonner »", async () => {
  serve([lot("1.9.0")]);
  const { find } = await mount(LotRegion, { clock, board: "flux", lot: "1.9.0" });
  await settle();
  await click(find, "lot-abandon");
  await click(find, "lot-abandon-confirm");
  await settle();
  assert.deepEqual(puts(), [{ name: "1.9.0", state: "abandoned" }]);
  assert.equal(text(find("[data-test=lot-state]")), "abandonné");
  assert.equal(find("[data-test=lot-abandon]"), null);
  assert.equal(find("[data-test=lot-land]"), null);
  assert.equal(active(), "lot-reopen");
  await click(find, "lot-reopen");
  await settle();
  assert.equal(text(find("[data-test=lot-state]")), "ouvert");
  assert.equal(active(), "lot-abandon");
});

test("647:C5 a refused abandon is shown, the lot stays open, and the focus goes back to the button", async () => {
  serve([lot("1.9.0")]);
  gateway.on("PUT /api/boards/flux/lots", () => { throw gateway.failure(403, "au Directeur seul", "DIRECTOR"); });
  const { find } = await mount(LotRegion, { clock, board: "flux", lot: "1.9.0" });
  await settle();
  await click(find, "lot-abandon");
  await click(find, "lot-abandon-confirm");
  await settle();
  assert.match(text(find("[data-test=lot-error]")), /au Directeur seul/);
  assert.equal(text(find("[data-test=lot-state]")), "ouvert");
  assert.equal(active(), "lot-abandon");
});

test("598:C3 a landed lot is reopened by one click: PUT {name, state: 'open'}", async () => {
  serve([lot("1.8.0", "landed")]);
  const { find } = await mount(LotRegion, { clock, board: "flux", lot: "1.8.0" });
  await settle();
  assert.equal(find("[data-test=lot-land]"), null);
  await click(find, "lot-reopen");
  await settle();
  assert.deepEqual(gateway.to("PUT /api/boards/flux/lots").map((c) => c.body), [{ name: "1.8.0", state: "open" }]);
  assert.match(text(find("[data-test=lot-state]")), /ouvert/i);
});

test("598:C3 the goal is changed in place: PUT {name, goal} trimmed, and the new goal shows", async () => {
  serve([lot("1.9.0", "open", "Avant")]);
  const { find } = await mount(LotRegion, { clock, board: "flux", lot: "1.9.0" });
  await settle();
  await click(find, "lot-goal-edit");
  const field = find("[data-test=lot-goal-field]") as HTMLTextAreaElement;
  assert.equal(field.value, "Avant");
  field.value = "  Après  ";
  field.dispatchEvent(new Event("input"));
  await nextTick();
  await click(find, "lot-goal-save");
  await settle();
  assert.deepEqual(gateway.to("PUT /api/boards/flux/lots").map((c) => c.body), [{ name: "1.9.0", goal: "Après" }]);
  assert.match(text(find("[data-test=lot-goal]")), /Après/);
  assert.equal(find("[data-test=lot-goal-field]"), null);
});

test("598:C3 a refusal is shown, and the lot stays as it was", async () => {
  serve([lot("1.9.0")]);
  gateway.on("PUT /api/boards/flux/lots", () => { throw gateway.failure(422, "le lot a déjà atterri", "LANDED"); });
  const { find } = await mount(LotRegion, { clock, board: "flux", lot: "1.9.0" });
  await settle();
  await click(find, "lot-land");
  await click(find, "lot-land-confirm");
  await settle();
  assert.match(text(find("[data-test=lot-error]")), /a déjà atterri/);
  assert.match(text(find("[data-test=lot-state]")), /ouvert/i);
});

test("598:C4 a lot the board does not know is a notice, not an error, with the way back to the board", async () => {
  serve([lot("1.9.0")]);
  const { find } = await mount(LotRegion, { clock, board: "flux", lot: "zéro" });
  await settle();
  assert.ok(find("[data-test=lot-unknown]"));
  assert.equal(find("[data-test=lot-error]"), null);
});

for (const [when, answer, why] of [["not read yet", () => new Promise(() => undefined), ""], ["refused", () => { throw gateway.failure(422, "flux.toml ne se lit pas"); }, "flux.toml ne se lit pas"]] as const) {
  test(`a board ${when} is not said to have no such lot`, async () => {
    gateway.on("GET /api/boards/flux", answer);
    const { find } = await mount(LotRegion, { clock, board: "flux", lot: "1.9.0" });
    await settle();
    assert.deepEqual([!!find("[data-test=lot-unknown]"), find("[data-test=lot-error]")?.textContent!.trim() ?? ""], [false, why]);
  });
}

test("598:C4 a lot with a dot, an accent and a blank is found by its name as the route hands it back", async () => {
  serve([lot("1.9.0", "open", "a"), lot("Lot été 2", "open", "b")]);
  for (const name of ["1.9.0", "Lot été 2"]) {
    const { find } = await mount(LotRegion, { clock, board: "flux", lot: name });
    await settle();
    assert.equal(text(find("[data-test=lot-name]")), name);
  }
});

test("598:R6 a goal refused keeps the field open with the typed text", async () => {
  serve([lot("1.9.0", "open", "Avant")]);
  gateway.on("PUT /api/boards/flux/lots", () => { throw gateway.failure(422, "objectif trop long", "GOAL_TOO_LONG"); });
  const { find } = await mount(LotRegion, { clock, board: "flux", lot: "1.9.0" });
  await settle();
  await click(find, "lot-goal-edit");
  const field = find("[data-test=lot-goal-field]") as HTMLTextAreaElement;
  field.value = "Trop long";
  field.dispatchEvent(new Event("input"));
  await nextTick();
  await click(find, "lot-goal-save");
  await settle();
  assert.match(text(find("[data-test=lot-error]")), /trop long/);
  assert.equal((find("[data-test=lot-goal-field]") as HTMLTextAreaElement).value, "Trop long");
});

test("635:C1 the head counts the lot's open conversations, and those that wait, in a link to the panel; with none there is no link", async () => {
  const conv = (archived: boolean, awaits: boolean) => ({ key: `${archived}${awaits}`, name: "a", archived, current: { awaits } });
  serve([lot("1.9.0"), lot("2.0.0")]);
  gateway.on("GET /api/boards/flux/lots/1.9.0/conversations", { conversations: [conv(false, true), conv(false, false), conv(true, true)], steward: "satie", steward_name: "Satie" });
  gateway.on("GET /api/boards/flux/lots/2.0.0/conversations", { conversations: [], steward: "satie", steward_name: "Satie" });
  const { find } = await mount(LotRegion, { clock, board: "flux", lot: "1.9.0" });
  await settle();
  const link = find("[data-test=lot-talks]")!;
  assert.equal(link.getAttribute("href"), "#lot-talk");
  assert.equal(link.querySelector("[data-kind=open] .num")!.textContent, "2");
  assert.equal(link.querySelector("[data-kind=yours] .num")!.textContent, "1");
  const none = await mount(LotRegion, { clock, board: "flux", lot: "2.0.0" });
  await settle();
  assert.equal(none.find("[data-test=lot-talks]"), null);
});

test("635:C8 a goal written while the lot is read replaces the former, marked, with the time and « Avant » to unfold it; the first read marks nothing", async () => {
  serve([lot("1.9.0", "open", "Les exercices")]);
  const { find } = await mount(LotRegion, { clock, board: "flux", lot: "1.9.0" });
  await settle();
  assert.equal(find("[data-test=lot-goal]")!.getAttribute("data-new"), null);
  assert.equal(find("[data-test=lot-goal-was]"), null);
  lots = [lot("1.9.0", "open", "Les exercices, sans les vidéos")];   // the steward wrote it
  await tick(30_000);
  assert.equal(text(find("[data-test=lot-goal]")), "Les exercices, sans les vidéos");
  assert.equal(find("[data-test=lot-goal]")!.getAttribute("data-new"), "");
  assert.match(text(find("[data-test=lot-goal-was]")), /Modifié à \d\d:33/);
  assert.equal(find("[data-test=lot-goal-before]"), null);
  await click(find, "lot-goal-unfold");
  assert.equal(text(find("[data-test=lot-goal-before]")), "Les exercices");
});

test("635:C8 a lot that had no goal says so under « Avant »", async () => {
  serve([lot("1.9.0")]);
  const { find } = await mount(LotRegion, { clock, board: "flux", lot: "1.9.0" });
  await settle();
  lots = [lot("1.9.0", "open", "Neuf")];
  await tick(30_000);
  await click(find, "lot-goal-unfold");
  assert.match(text(find("[data-test=lot-goal-before]")), /Pas d'objectif/);
});

test("647:C5 while a goal is being saved, the confirmation cannot be sent", async () => {
  serve([lot("1.9.0")]);
  const { find } = await mount(LotRegion, { clock, board: "flux", lot: "1.9.0" });
  await settle();
  gateway.on("PUT /api/boards/flux/lots", () => new Promise(() => {}));
  await click(find, "lot-goal-edit");
  await click(find, "lot-abandon");
  await click(find, "lot-goal-save");
  assert.equal((find("[data-test=lot-abandon-confirm]") as HTMLButtonElement).disabled, true);
});

test("647:C5 a lot put away elsewhere while the confirmation is shown closes it, and nothing is sent", async () => {
  for (const [ask, state] of [["lot-land", "abandoned"], ["lot-abandon", "landed"]] as const) {
    serve([lot("1.9.0")]);
    const { find, unmount } = await mount(LotRegion, { clock, board: "flux", lot: "1.9.0" });
    await settle();
    await click(find, ask);
    lots = [lot("1.9.0", state)];
    await tick(30_000);
    const [asked, reopen] = [find(`[data-test=${ask}-ask]`), find("[data-test=lot-reopen]")];
    unmount();   // before the assertions: a failure would leave the region polling, and the run hanging
    assert.equal(!!asked, false);
    assert.ok(reopen);
    assert.deepEqual(puts(), []);
  }
});

const meaning = "Un lot est une version : branche `release/x.y.z`.";

test("664:C2 the board's meaning of a lot is read under the goal of an open, a landed and an abandoned lot; without one, nothing", async () => {
  for (const state of ["open", "landed", "abandoned"]) {
    serve([lot("1.9.0", state)], meaning);
    const { find, unmount } = await mount(LotRegion, { clock, board: "flux", lot: "1.9.0" });
    await settle();
    const [said, code] = [find("[data-test=lot-meaning]"), find("[data-test=lot-meaning] .md code")];
    unmount();
    assert.match(text(said), /Un lot est une version/, state);
    assert.equal(code!.textContent, "release/x.y.z");
  }
  serve([lot("1.9.0")]);
  const { find } = await mount(LotRegion, { clock, board: "flux", lot: "1.9.0" });
  await settle();
  assert.equal(find("[data-test=lot-meaning]"), null);
});

test("664:C2 « Atterrir » unfolds it above the question, « Annuler » folds it back, « Abandonner » leaves it as it was", async () => {
  serve([lot("1.9.0")], meaning);
  const { find } = await mount(LotRegion, { clock, board: "flux", lot: "1.9.0" });
  await settle();
  const unfolded = () => find("[data-test=lot-meaning] .clamp")!.getAttribute("data-open") === "true";
  assert.equal(unfolded(), false);
  await click(find, "lot-land");
  assert.equal(unfolded(), true);
  await click(find, "lot-land-cancel");
  assert.equal(unfolded(), false);
  await click(find, "lot-abandon");
  assert.equal(unfolded(), false);
});

type Mounted = Awaited<ReturnType<typeof mount>>;
const went: unknown[] = [];
const posts = () => gateway.calls.filter((c) => c.method === "POST");
const serveRename = (initial: L[]) => {
  serve(initial);
  went.length = 0;
  gateway.on("POST /api/boards/flux/lots/1.9.0/rename", ({ body }: { body: { to: string } }) => {
    lots = lots.map((l) => (l.name === "1.9.0" ? { ...l, name: body.to } : l));
    return { board: "flux", lots };
  });
};
const button = (m: Mounted, test: string) => m.find(`[data-test=${test}]`) as HTMLButtonElement;
const nameField = (m: Mounted) => m.find("[data-test=lot-rename-field]") as HTMLInputElement | null;
const renaming = async (m: Mounted) => { await click(m.find, "lot-rename-edit"); await nextTick(); return nameField(m)!; };
const type = async (el: HTMLInputElement, value: string) => { el.value = value; el.dispatchEvent(new Event("input")); await nextTick(); };
const press = async (el: HTMLElement, key: string) => { el.dispatchEvent(new KeyboardEvent("keydown", { key, bubbles: true, cancelable: true })); await nextTick(); await nextTick(); };
const why = () => [...document.querySelectorAll("[data-test=board-lothead] [role=alert]")].map(text).join(" | ");
const region = async (name = "1.9.0") => {
  const m = await mount(LotRegion, { clock, board: "flux", lot: name });
  await settle();
  return m;
};

test("663:C1 the pencil is there in the three states, off while the goal is edited or a question is asked", async () => {
  for (const state of ["open", "landed", "abandoned"]) {
    serveRename([lot("1.9.0", state)]);
    const m = await region();
    assert.equal(button(m, "lot-rename-edit").disabled, false, state);
    assert.equal(button(m, "lot-rename-edit").getAttribute("aria-label"), "Renommer le lot");
    m.unmount();
  }
  serveRename([lot("1.9.0")]);
  const m = await region();
  await click(m.find, "lot-goal-edit");
  assert.equal(button(m, "lot-rename-edit").disabled, true);
  await click(m.find, "lot-goal-cancel");
  await click(m.find, "lot-abandon");
  assert.equal(button(m, "lot-rename-edit").disabled, true);
});

test("663:C1 the field opens on the name, selected, counted, and the other gestures give way", async () => {
  serveRename([lot("1.9.0")]);
  const m = await region();
  const input = await renaming(m);
  assert.equal(input.value, "1.9.0");
  assert.equal(input.getAttribute("aria-label"), "Nom du lot");
  assert.equal(document.activeElement, input);
  assert.equal([input.selectionStart, input.selectionEnd].join("-"), "0-5");
  assert.equal(text(m.find("[data-test=lot-rename-count]")), "5/40");
  assert.equal(m.find("[data-test=lot-land]"), null);
  assert.equal(m.find("[data-test=lot-goal-edit]"), null);
});

test("663:C1 Escape, the cross, leaving and the same name send nothing", async () => {
  serveRename([lot("1.9.0")]);
  const m = await region();
  let input = await renaming(m);
  await type(input, "autre");
  await press(input, "Escape");
  assert.equal(nameField(m), null);
  input = await renaming(m);
  await type(input, "autre");
  await click(m.find, "lot-rename-cancel");
  await nextTick();
  assert.equal(nameField(m), null);
  input = await renaming(m);
  await type(input, "autre");
  input.dispatchEvent(new FocusEvent("focusout", { bubbles: true, relatedTarget: null }));
  await nextTick();
  assert.equal(nameField(m), null);
  input = await renaming(m);
  await type(input, "  1.9.0 ");
  await press(input, "Enter");
  await settle();
  assert.equal(nameField(m), null);
  assert.deepEqual(posts(), []);
});

test("663:C5 a refused text turns ✓ off and Enter sends nothing; an empty one says so only at Enter", async () => {
  serveRename([lot("1.9.0"), lot("1.10.0", "open", "", 3)]);
  const m = await region();
  const input = await renaming(m);
  await type(input, "1.10.0");
  assert.equal(button(m, "lot-rename-save").disabled, true);
  assert.equal(why(), "1.10.0 existe déjà (ouvert, 3 cartes)");
  assert.equal(input.getAttribute("aria-invalid"), "true");
  await press(input, "Enter");
  await type(input, "   ");
  assert.equal(button(m, "lot-rename-save").disabled, true);
  assert.equal(why(), "");
  await press(input, "Enter");
  assert.equal(why(), "Un lot porte un nom");
  assert.equal(nameField(m), input);
  assert.deepEqual(posts(), []);
});

test("663:C1 Enter sends {to} with blanks folded; done, the new name shows, the address is replaced, the pencil has the focus and no notice was ever drawn", async () => {
  serveRename([lot("1.9.0", "open", "Le but", 2)]);
  const m = await region();
  nuxt.onNavigate = async (to, options) => { went.push([to, options]); await m.set({ lot: "Lot neuf" }); };   // the route follows
  const input = await renaming(m);
  await type(input, "  Lot    neuf ");
  let notice = false;
  let alarmed = "";
  const seen = new MutationObserver(() => { if (document.querySelector("[data-test=lot-unknown]")) notice = true; alarmed ||= why(); });
  seen.observe(document.body, { childList: true, subtree: true, characterData: true });
  await press(input, "Enter");
  await settle();
  seen.disconnect();
  assert.deepEqual(posts().map((c) => c.body), [{ to: "Lot neuf" }]);
  assert.deepEqual(went, [["/boards/flux/lots/Lot%20neuf", { replace: true }]]);
  assert.equal(notice, false);
  assert.equal(alarmed, "", "the lot's own new name, read back while the field closes, is no name taken");
  assert.equal(text(m.find("[data-test=lot-name]")), "Lot neuf");
  assert.equal(nameField(m), null);
  assert.equal(active(), "lot-rename-edit");
});

test("who left while the lot was being renamed stays where they went: the address of their page is not replaced", async () => {
  serveRename([lot("1.9.0")]);
  const m = await region();
  const input = await renaming(m);
  await type(input, "Lot neuf");
  assert.deepEqual(await ledOnceGone("POST /api/boards/flux/lots/1.9.0/rename", { board: "flux", lots }, () => press(input, "Enter")), []);
});

test("663:C5 a name taken meanwhile is refused once, under the field, the text kept", async () => {
  serveRename([lot("1.9.0")]);
  gateway.on("POST /api/boards/flux/lots/1.9.0/rename", () => { throw gateway.failure(409, "2.0.0 existe déjà", "LOT_TAKEN"); });
  const m = await region();
  nuxt.onNavigate = (to) => went.push(to);
  const input = await renaming(m);
  await type(input, "2.0.0");
  await press(input, "Enter");
  await settle();
  assert.equal(nameField(m)!.value, "2.0.0");
  assert.match(why(), /^2\.0\.0 existe déjà$/);
  assert.equal(m.find("[data-test=lot-error]"), null);
  assert.equal(button(m, "lot-rename-save").disabled, true);
  await press(input, "Escape");
  assert.equal(m.find("[data-test=lot-error]"), null);
  await click(m.find, "lot-goal-edit");
  assert.equal(!!m.find("[data-test=lot-error]"), false, "the refusal left behind does not come back");
  assert.deepEqual(went, []);
});

test("663:C1 while a rename goes nothing is read under the name the gateway may know no more; then the reads go on, the rename refused or not", async () => {
  const talk = (name: string) => `GET /api/boards/flux/lots/${name}/conversations`;
  const post = "POST /api/boards/flux/lots/1.9.0/rename";
  const read = (name: string) => gateway.to(talk(name)).length;
  for (const refused of [false, true]) {
    serveRename([lot("1.9.0")]);
    for (const name of ["1.9.0", "1.10.0"]) gateway.on(talk(name), { conversations: [], steward: "", steward_name: "" });
    const written = gateway.routes.get(post) as (call: unknown) => unknown;
    gateway.on(post, (call: unknown) => {
      const answer = refused ? undefined : written(call);
      mock.timers.tick(3000);   // slow to answer: a period of the reads goes by
      if (refused) throw gateway.failure(409, "1.10.0 existe déjà", "LOT_TAKEN");
      return answer;
    });
    const m = await region();
    nuxt.onNavigate = () => m.set({ lot: "1.10.0" });   // the route follows
    const input = await renaming(m);
    await type(input, "1.10.0");
    const former = read("1.9.0");
    assert.ok(former > 0);
    await press(input, "Enter");
    await settle();
    assert.equal(read("1.9.0"), former, `nothing read of 1.9.0 meanwhile, ${refused ? "refused" : "renamed"}`);
    const name = refused ? "1.9.0" : "1.10.0";
    const since = read(name);
    await tick(2000);
    assert.ok(read(name) > since, `${name} is read again after it`);
    m.unmount();
  }
});

const said = (m: Mounted) => m.find("[data-test=lot-rename-said]");
const talkOf = (lot: string, steward: string) => gateway.on(`GET /api/boards/flux/lots/${lot}/conversations`, { conversations: [], steward, steward_name: steward });

test("665:C11 665:C12 while the name is typed, a sentence says what follows: the steward aligns, there is none, or the lot is closed", async () => {
  const cases = [
    ["open", "satie", "Le steward du lot alignera ce que ce board définit pour un lot, et préviendra les cartes."],
    ["open", "", "Seul le nom change dans Debussy : ce board n'a pas de steward de lot."],
    ["landed", "", "Seul le nom change dans Debussy : ce board n'a pas de steward de lot."],
    ["landed", "satie", "Lot atterri : seul le nom change dans Debussy, son steward n'est pas prévenu."],
    ["abandoned", "satie", "Lot abandonné : seul le nom change dans Debussy, son steward n'est pas prévenu."],
  ] as const;
  for (const [state, steward, sentence] of cases) {
    serveRename([lot("1.9.0", state)]);
    gateway.on("GET /api/boards/flux", () => ({ board: { id: "flux", name: "Flux", lots, lots_meaning: meaning }, clones: [] }));
    talkOf("1.9.0", steward);
    const m = await region();
    assert.equal(said(m), null);
    await renaming(m);
    const [sentenceSaid, unfolded] = [text(said(m)), m.find("[data-test=lot-meaning] .clamp")!.getAttribute("data-open")];
    m.unmount();
    assert.equal(sentenceSaid, sentence);
    assert.equal(unfolded, "true");
  }
});

test("665:C11 no sentence while the post is not read", async () => {
  serveRename([lot("1.9.0")]);
  gateway.on("GET /api/boards/flux/lots/1.9.0/conversations", () => new Promise(() => {}));
  const m = await region();
  await renaming(m);
  assert.equal(said(m), null);
});

test("665:C13 a steward not told is said under the new name, not on another lot, and gone at the next gesture", async () => {
  serveRename([lot("1.9.0"), lot("2.0.0")]);
  for (const name of ["1.9.0", "1.10.0", "2.0.0"]) talkOf(name, "satie");
  gateway.on("POST /api/boards/flux/lots/1.9.0/rename", () => {
    lots = [lot("1.10.0"), lot("2.0.0")];
    return { board: "flux", lots, untold: "Debussy est en pause" };
  });
  const m = await region();
  nuxt.onNavigate = () => m.set({ lot: "1.10.0" });
  const input = await renaming(m);
  await type(input, "1.10.0");
  await press(input, "Enter");
  await settle();
  const notice = () => m.find("[data-test=lot-untold]");
  assert.equal(text(notice()), "Lot renommé, mais son steward n'a pas reçu le message : Debussy est en pause. Écrivez-lui pour lancer l'alignement.");
  await m.set({ lot: "2.0.0" });
  await settle();
  assert.equal(notice(), null);
  await m.set({ lot: "1.10.0" });
  await settle();
  assert.ok(notice());
  await click(m.find, "lot-abandon");
  await click(m.find, "lot-abandon-confirm");
  await settle();
  assert.equal(notice(), null);
});
