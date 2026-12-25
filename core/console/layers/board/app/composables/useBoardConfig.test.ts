import { test } from "node:test";
import assert from "node:assert/strict";
import { createSSRApp, defineComponent, ref } from "vue";
import { renderToString } from "vue/server-renderer";
import { gateway, mountComposable, nuxt, tick, startEach } from "../../../../test/composable.ts";
import { i18n } from "../../../../test/i18n.ts";
import { useBoardConfig } from "./useBoardConfig.ts";

startEach(import.meta.url);

const file = (text: string) => ({ status: "ok", text });
const board = (definition: string) => ({ board: { id: "b1" }, definition });
const open = () => mountComposable(() => useBoardConfig(ref("b1")));

test("the draft starts as the file says; the file read again moves it while it is not edited", async () => {
  gateway.on("GET /api/boards/b1", board("v1"));
  gateway.on("GET /api/boards/b1/file", file("v1"));
  const { result, unmount } = await open();
  assert.equal(result.draft.value, "v1");
  assert.equal(result.dirty.value, false);

  gateway.on("GET /api/boards/b1/file", file("v2"));
  await result.reread();
  assert.equal(result.draft.value, "v2");
  await unmount();
});

test("an edited draft is kept when the file changes; reset takes the file back", async () => {
  gateway.on("GET /api/boards/b1", board("v1"));
  gateway.on("GET /api/boards/b1/file", file("v1"));
  const { result, unmount } = await open();
  result.draft.value = "my edit";
  assert.equal(result.dirty.value, true);

  gateway.on("GET /api/boards/b1/file", file("v2"));
  await result.reread();
  assert.equal(result.draft.value, "my edit");
  assert.equal(result.dirty.value, true);

  result.reset();
  assert.equal(result.draft.value, "v2");
  assert.equal(result.dirty.value, false);
  await unmount();
});

test("a file that changes under an edited draft says so; resuming takes the file and asks the check again; an intact draft never says it", async () => {
  gateway.on("GET /api/boards/b1", board("v1"));
  gateway.on("GET /api/boards/b1/file", file("v1"));
  gateway.on("POST /api/boards/check", { workflow: null, places: {} });
  const { result, unmount } = await open();
  gateway.on("GET /api/boards/b1/file", file("v2"));
  await result.reread();
  assert.equal(result.stale.value, false);

  result.draft.value = "my edit";
  gateway.on("GET /api/boards/b1/file", file("v3"));
  await result.reread();
  assert.equal(result.draft.value, "my edit");
  assert.equal(result.stale.value, true);

  await tick(500);
  const asked = gateway.to("POST /api/boards/check").length;
  result.resume();
  assert.equal(result.draft.value, "v3");
  assert.equal(result.stale.value, false);
  assert.equal(result.dirty.value, false);
  await tick(0);
  await tick(500);
  assert.deepEqual(gateway.to("POST /api/boards/check").at(-1)!.body, { text: "v3" });
  assert.equal(gateway.to("POST /api/boards/check").length, asked + 1);
  await unmount();
});

test("going back to the file or saving ends the notice", async () => {
  gateway.on("GET /api/boards/b1", board("v1"));
  gateway.on("GET /api/boards/b1/file", file("v1"));
  const { result, unmount } = await open();
  result.draft.value = "my edit";
  gateway.on("GET /api/boards/b1/file", file("v2"));
  await result.reread();
  assert.equal(result.stale.value, true);
  result.reset();
  assert.equal(result.stale.value, false);
  await unmount();
});

test("a missing file leaves the active definition as the draft", async () => {
  gateway.on("GET /api/boards/b1", board("active"));
  gateway.on("GET /api/boards/b1/file", { status: "missing", text: "" });
  const { result, unmount } = await open();
  assert.equal(result.draft.value, "active");
  await unmount();
});

test("the file is read again when the active definition changes, not on every tick", async () => {
  gateway.on("GET /api/boards/b1", board("v1"));
  gateway.on("GET /api/boards/b1/file", file("v1"));
  const { unmount } = await open();
  await tick(2000);
  assert.equal(gateway.to("GET /api/boards/b1/file").length, 1);

  gateway.on("GET /api/boards/b1", board("v2"));
  gateway.on("GET /api/boards/b1/file", file("v2"));
  await tick(2000);
  assert.equal(gateway.to("GET /api/boards/b1/file").length, 2);
  await unmount();
});

test("saving writes the draft, reads the board and its file again, and the draft is the file", async () => {
  gateway.on("GET /api/boards/b1", board("v1"));
  gateway.on("GET /api/boards/b1/file", file("v1"));
  gateway.on("PUT /api/boards/b1/definition", () => {
    gateway.on("GET /api/boards/b1", board("v3"));
    gateway.on("GET /api/boards/b1/file", file("v3"));
    return { id: "b1" };
  });
  const { result, unmount } = await open();
  result.draft.value = "v3";
  assert.equal(await result.save(), true);
  assert.deepEqual(gateway.to("PUT /api/boards/b1/definition")[0]!.body, { text: "v3" });
  assert.equal(result.draft.value, "v3");
  assert.equal(result.dirty.value, false);
  await unmount();
});

test("a refused save keeps the draft and says why, under the save alone", async () => {
  gateway.on("GET /api/boards/b1", board("v1"));
  gateway.on("GET /api/boards/b1/file", file("v1"));
  gateway.on("PUT /api/boards/b1/definition", () => { throw gateway.failure(422, "définition invalide"); });
  const { result, unmount } = await open();
  result.draft.value = "broken";
  assert.equal(await result.save(), false);
  assert.equal(result.draft.value, "broken");
  assert.equal(result.editing.failure.value, "définition invalide");
  assert.equal(result.cloning.failure.value, "");
  await unmount();
});

test("a path is typed and designated for one repository: the others' typing is kept, and the repository's own empties", async () => {
  gateway.on("GET /api/boards/b1", board("v1"));
  gateway.on("GET /api/boards/b1/file", file("v1"));
  gateway.on("PUT /api/boards/b1/clone", { path: "/srv/api", designated: true, present: false, repository: "api" });
  const { result, unmount } = await open();
  result.paths.value = { app: "/srv/app", api: " /srv/api " };
  assert.equal(await result.designate("api"), true);
  assert.deepEqual(gateway.to("PUT /api/boards/b1/clone")[0]!.body, { path: "/srv/api", repository: "api" });
  assert.deepEqual(result.paths.value, { app: "/srv/app", api: "" });
  await unmount();
});

const flowOf = (id: string) => ({ workflow: { states: [{ id }], edges: [], types: [] } });

test("the draft's workflow is read when the page opens, then a moment after the typing stops; a draft that does not read keeps the last one", async () => {
  gateway.on("GET /api/boards/b1", board("v1"));
  gateway.on("GET /api/boards/b1/file", file("v1"));
  gateway.on("POST /api/boards/check", flowOf("first"));
  const { result, unmount } = await open();
  await tick(0);
  assert.equal(result.flow.value!.states[0]!.id, "first");
  gateway.on("POST /api/boards/check", flowOf("second"));
  result.draft.value = "typed";
  await tick(0);
  await tick(500);
  assert.equal(result.flow.value!.states[0]!.id, "second");
  gateway.on("POST /api/boards/check", () => { throw gateway.failure(422, "board.name : manque"); });
  result.draft.value = "typed too";
  await tick(0);
  await tick(500);
  assert.equal(result.flow.value!.states[0]!.id, "second");
  assert.notEqual(result.flowProblem.value, "");
  await unmount();
});

test("the editor is sent to a line, or nowhere when the state has none", async () => {
  gateway.on("GET /api/boards/b1", board("v1"));
  gateway.on("GET /api/boards/b1/file", file("v1"));
  gateway.on("POST /api/boards/check", flowOf("a"));
  const { result, unmount } = await open();
  result.reveal(0);
  assert.equal(result.cursor.value, null);
  result.reveal(7);
  assert.equal(result.cursor.value!.line, 7);
  await unmount();
});

test("the workflow's zones are all unfolded; one folds, and unfolds, by its column", async () => {
  gateway.on("GET /api/boards/b1", board("v1"));
  gateway.on("GET /api/boards/b1/file", file("v1"));
  const { result, unmount } = await open();
  assert.deepEqual(result.zonesFolded.value, []);
  result.foldZone("build");
  result.foldZone("ship");
  assert.deepEqual(result.zonesFolded.value, ["build", "ship"]);
  result.foldZone("build");
  assert.deepEqual(result.zonesFolded.value, ["ship"]);
  await unmount();
});

test("folding a zone lets go of what was selected inside it, a state or a link that touches it; what is outside stays", async () => {
  gateway.on("GET /api/boards/b1", board("v1"));
  gateway.on("GET /api/boards/b1/file", file("v1"));
  gateway.on("POST /api/boards/check", { name: "b", start: "a", states: ["a", "b", "c"], workflow: {
    states: [], edges: [], types: [], flat: false, stage_edges: [],
    stages: [{ id: "one", label: "Un", states: ["a", "b"] }, { id: "two", label: "Deux", states: ["c"] }] } });
  const { result, unmount } = await open();
  await tick(0);
  for (const [selected, gone] of [["a", true], ["a>b", true], ["b>c", true], ["c", false], ["c>c", false], ["", false]] as const) {
    result.selected.value = selected;
    result.foldZone("one");
    assert.equal(result.selected.value === "", selected === "" || gone, selected);
    result.foldZone("one");
  }
  await unmount();
});

test("the agent lit in the drawing is let go once the drawing read again no longer has a state it stands on", async () => {
  gateway.on("GET /api/boards/b1", board("v1"));
  gateway.on("GET /api/boards/b1/file", file("v1"));
  const state = (recruits: string[]) => ({ id: "a", label: "A", stage: "a", start: true, end: "", rank: 0, line: 1, anywhere: false, entry: [], types: [], steward: "", recruits });
  const drawn = (recruits: string[]) => ({ name: "b", start: "a", states: ["a"], workflow: { states: [state(recruits)], edges: [], types: [], flat: true, stage_edges: [], stages: [] } });
  gateway.on("POST /api/boards/check", drawn(["chopin"]));
  const { result, unmount } = await open();
  await tick(0);
  result.lit.value = "chopin";
  gateway.on("POST /api/boards/check", drawn(["chopin"]));
  result.draft.value = `${result.draft.value}\n# same recruit`;
  await tick(450);
  assert.equal(result.lit.value, "chopin");
  gateway.on("POST /api/boards/check", drawn([]));
  result.draft.value = `${result.draft.value}\n# no recruit`;
  await tick(450);
  assert.equal(result.lit.value, "");
  await unmount();
});

const placed = (places: Record<string, number>) => ({ name: "b", start: "a", states: ["a"], workflow: { states: [], edges: [], types: [] }, places });

test("the page opens on one check: the active definition's says its places and the workflow drawn first; a file that is not it has a check of its own", async () => {
  gateway.on("POST /api/boards/check", (req: { body: { text: string } }) => ({ ...flowOf(req.body.text), places: { "board.name": 2 } }));
  const opens = async (id: string, text: string) => {
    gateway.on(`GET /api/boards/${id}`, board("active"));
    gateway.on(`GET /api/boards/${id}/file`, file(text));
    const from = gateway.to("POST /api/boards/check").length;
    let atReady: string | undefined;
    const { result, unmount } = await mountComposable(() => { const c = useBoardConfig(ref(id)); void c.ready.then(() => { atReady = c.flow.value?.states[0]!.id; }); return c; });
    await tick(600);
    const seen = [atReady, result.flow.value!.states[0]!.id, gateway.to("POST /api/boards/check").slice(from).map((c) => (c.body as { text: string }).text)];
    await unmount();
    return seen;
  };
  assert.deepEqual(await opens("b1", "active"), ["active", "active", ["active"]]);
  assert.deepEqual(await opens("b2", "edited by hand"), [undefined, "edited by hand", ["active", "edited by hand"]]);
});

test("places are those of the active definition, not of the draft: the draft's typing does not ask for them again", async () => {
  gateway.on("GET /api/boards/b1", board("active"));
  gateway.on("GET /api/boards/b1/file", file("active"));
  gateway.on("POST /api/boards/check", (req: { body: { text: string } }) => req.body.text === "active" ? placed({ "board.name": 2 }) : placed({ "board.name": 9 }));
  const { result, unmount } = await open();
  await tick(0);
  assert.deepEqual(result.places.value, { "board.name": 2 });
  result.draft.value = "typed";
  await tick(600);
  assert.deepEqual(result.places.value, { "board.name": 2 });
  await unmount();
});

test("places are read again when the active definition changes", async () => {
  gateway.on("GET /api/boards/b1", board("v1"));
  gateway.on("GET /api/boards/b1/file", file("v1"));
  gateway.on("POST /api/boards/check", (req: { body: { text: string } }) => placed({ [req.body.text]: 1 }));
  const { result, unmount } = await open();
  await tick(0);
  assert.deepEqual(result.places.value, { v1: 1 });
  gateway.on("GET /api/boards/b1", board("v2"));
  gateway.on("GET /api/boards/b1/file", file("v2"));
  await result.refresh();
  await tick(0);
  assert.deepEqual(result.places.value, { v2: 1 });
  await unmount();
});

test("a link into the file exists only while the editor shows the active definition, and the file is the one adopted", async () => {
  gateway.on("GET /api/boards/b1", board("active"));
  gateway.on("GET /api/boards/b1/file", file("active"));
  gateway.on("POST /api/boards/check", placed({ board: 1 }));
  const { result, unmount } = await open();
  await tick(0);
  assert.equal(result.linked.value, true);
  result.draft.value = "typed";
  assert.equal(result.linked.value, false);
  result.reset();
  assert.equal(result.linked.value, true);
  gateway.on("GET /api/boards/b1/file", { status: "changed", text: "other" });
  await result.reread();
  assert.equal(result.linked.value, false);
  await unmount();
});

test("a refused check leaves no places and says why; no link", async () => {
  gateway.on("GET /api/boards/b1", board("active"));
  gateway.on("GET /api/boards/b1/file", file("active"));
  gateway.on("POST /api/boards/check", () => { throw gateway.failure(422, "board.name : manque"); });
  const { result, unmount } = await open();
  await tick(0);
  assert.equal(result.places.value, null);
  assert.notEqual(result.placesProblem.value, "");
  assert.equal(result.linked.value, false);
  await unmount();
});

test("?vue=fichier is the file mode; any other value, or none, is the view", async () => {
  gateway.on("GET /api/boards/b1", board("v1"));
  gateway.on("GET /api/boards/b1/file", file("v1"));
  const { result, unmount } = await open();
  assert.equal(result.mode.value, "view");
  nuxt.route.query = { vue: "fichier" };
  assert.equal(result.mode.value, "file");
  nuxt.route.query = { vue: "autre" };
  assert.equal(result.mode.value, "view");
  await unmount();
});

test("choosing a mode writes it in the address, keeping the rest of it; the view leaves none", async () => {
  gateway.on("GET /api/boards/b1", board("v1"));
  gateway.on("GET /api/boards/b1/file", file("v1"));
  nuxt.route.query = { x: "1" };
  const { result, unmount } = await open();
  await result.setMode("file");
  assert.deepEqual(nuxt.route.query, { x: "1", vue: "fichier" });
  await result.setMode("view");
  assert.deepEqual(nuxt.route.query, { x: "1" });
  await unmount();
});

test("revealing a line goes to the file mode, where the editor is, and sets the cursor", async () => {
  gateway.on("GET /api/boards/b1", board("v1"));
  gateway.on("GET /api/boards/b1/file", file("v1"));
  const { result, unmount } = await open();
  result.reveal(7);
  assert.equal(result.cursor.value?.line, 7);
  assert.equal(nuxt.route.query.vue, "fichier");
  await unmount();
});

test("a configuration seen again is drawn on the check the tab keeps, then on the one it has just read: an agent renamed meanwhile is said", async () => {
  nuxt.kept = true;
  gateway.on("GET /api/boards/b1", board("v1"));
  gateway.on("GET /api/boards/b1/file", file("v1"));
  gateway.on("POST /api/boards/check", flowOf("bach"));
  const first = await open();
  await first.unmount();
  gateway.on("POST /api/boards/check", flowOf("clara"));
  const again = await open();
  assert.deepEqual(again.result.flow.value, flowOf("clara").workflow);
  await again.unmount();
});

test("the server, where no watcher runs, draws the page once it is ready with the definition's places, the file's draft and the workflow: the client renders the same", async () => {
  gateway.on("GET /api/boards/b1", board("v1"));
  gateway.on("GET /api/boards/b1/file", file("v1"));
  gateway.on("POST /api/boards/check", placed({ "board.name": 3 }));
  let drawn: unknown;
  await renderToString(createSSRApp(defineComponent({ async setup() {
    const c = useBoardConfig(ref("b1"));
    await c.ready;
    drawn = { places: c.places.value, draft: c.draft.value, dirty: c.dirty.value, flow: c.flow.value };
    return () => null;
  } })).use(i18n));
  assert.deepEqual(drawn, { places: { "board.name": 3 }, draft: "v1", dirty: false, flow: placed({}).workflow });
});

test("?vue=versions is the versions mode, and setting it writes the address", async () => {
  gateway.on("GET /api/boards/b1", board("v1"));
  gateway.on("GET /api/boards/b1/file", file("v1"));
  nuxt.route.query = { vue: "versions" };
  const { result, unmount } = await open();
  assert.equal(result.mode.value, "versions");
  nuxt.route.query = { x: "1" };
  nuxt.onNavigate = (to) => { nuxt.route.query = (to as { query: Record<string, string> }).query; };
  await result.setMode("versions");
  assert.deepEqual(nuxt.route.query, { x: "1", vue: "versions" });
  await unmount();
});
