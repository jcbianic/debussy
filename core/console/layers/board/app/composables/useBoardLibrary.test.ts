import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, nuxt, settle, shallowRef, startEach } from "../../../../test/composable.ts";
import type { BoardDependency, BoardPreview } from "../utils/boardLibrary.ts";
import { BOARD_LIBRARY_KEY } from "../utils/boardLibrary.ts";
import { tk } from "../../../../app/utils/i18n.ts";
import { useBoardLibrary, useBoardLibraryTally } from "./useBoardLibrary.ts";

startEach(import.meta.url);

const node = (word: string, source: string, version: string) => ({ kind: "agent", word, answer: "à tirer", source, version }) as BoardDependency;
const screen = { word: "tailles", source: "acme/templates", version: "abc1234", dependencies: [node("developer", "acme/templates", "abc1234"), node("critic", "acme/crew", "def5678")] } as BoardPreview;

const offers = [{ word: "tailles", source: "acme/templates", state: "offered" }, { word: "revue", source: "acme/crew", state: "pulled" }];

/** The page's composable, with a `changed` that counts, and the offers the layout would have read. */
async function page() {
  nuxt.data.set(BOARD_LIBRARY_KEY, { data: shallowRef(offers), error: shallowRef(undefined) });
  const changes = { n: 0 };
  const mounted = await mountComposable(() => useBoardLibrary(async () => { changes.n += 1; }));
  return { ...mounted, changes };
}

test("the page reads nothing: the offers are the layout's", async () => {
  const { result, unmount } = await page();
  assert.equal(gateway.calls.length, 0);
  assert.deepEqual(result.offers.value?.map((o) => o.word), ["tailles", "revue"]);
  await unmount();
});

test("the layout reads the offers once on the arrival, and none when the route stays in the Library", async () => {
  gateway.on("GET /api/library/boards", () => offers);
  const on = shallowRef(false);
  const { result, unmount } = await mountComposable(() => useBoardLibraryTally(() => on.value));
  assert.equal(gateway.to("GET /api/library/boards").length, 0);
  assert.equal(result.tallies[tk("board.library.kind")]!.value, null);
  on.value = true;
  await settle();
  on.value = true;
  await settle();
  assert.equal(gateway.to("GET /api/library/boards").length, 1);
  assert.deepEqual(result.tallies[tk("board.library.kind")]!.value, { "acme/templates": 1, "acme/crew": 1 });
  await result.refresh();
  assert.equal(gateway.to("GET /api/library/boards").length, 2);
  await unmount();
});

test("a pull sends the board's version and the version the screen read for each source of its tree, then tells the layout", async () => {
  gateway.on("POST /api/library/boards/tailles/pull", { word: "tailles", source: "acme/templates", state: "pulled", board: "k7m2qx", update: "" });
  const { result, changes, unmount } = await page();
  assert.equal(await result.pull(screen), true);
  assert.deepEqual(gateway.to("POST /api/library/boards/tailles/pull")[0]!.body, {
    source: "acme/templates", version: "abc1234", versions: { "acme/templates": "abc1234", "acme/crew": "def5678" }, repositories: {},
  });
  assert.equal(changes.n, 1);
  assert.equal(gateway.to("GET /api/library/boards").length, 0);
  await unmount();
});

test("a pull sends the repository named in each slot of the screen, trimmed", async () => {
  gateway.on("POST /api/library/boards/tailles/pull", { word: "tailles", source: "acme/templates", state: "pulled", board: "k7m2qx", update: "" });
  const { result, unmount } = await page();
  const slotted = { ...screen, slots: [{ id: "produit", role: "", default: true }] } as BoardPreview;
  assert.equal(await result.pull(slotted, { produit: " acme/app ", autre: "acme/x" }), true);
  assert.deepEqual((gateway.to("POST /api/library/boards/tailles/pull")[0]!.body as { repositories: unknown }).repositories, { produit: "acme/app" });
  await unmount();
});

test("a term narrows the tally of the boards, and reads nothing", async () => {
  gateway.on("GET /api/library/boards", () => offers);
  const term = shallowRef("");
  const { result, unmount } = await mountComposable(() => useBoardLibraryTally(() => true, () => term.value));
  await settle();
  term.value = "REVUE";
  await settle();
  assert.deepEqual(result.tallies[tk("board.library.kind")]!.value, { "acme/crew": 1 });
  assert.equal(gateway.to("GET /api/library/boards").length, 1);
  await unmount();
});
