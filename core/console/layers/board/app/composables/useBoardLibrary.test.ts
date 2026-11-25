import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, startEach } from "../../../../test/composable.ts";
import type { BoardDependency, BoardPreview } from "../utils/boardLibrary.ts";
import { useBoardLibrary } from "./useBoardLibrary.ts";

startEach(import.meta.url);

const node = (word: string, source: string, version: string) => ({ kind: "agent", word, answer: "à tirer", source, version }) as BoardDependency;
const screen = { word: "tailles", source: "acme/templates", version: "abc1234", dependencies: [node("developer", "acme/templates", "abc1234"), node("critic", "acme/crew", "def5678")] } as BoardPreview;

test("a pull sends the board's version and the version the screen read for each source of its tree, then reads the offers again", async () => {
  gateway.on("GET /api/library/boards", []);
  gateway.on("POST /api/library/boards/tailles/pull", { word: "tailles", source: "acme/templates", state: "pulled", board: "k7m2qx", update: "" });
  const { result, unmount } = await mountComposable(() => useBoardLibrary());
  const reads = gateway.to("GET /api/library/boards").length;
  assert.equal(await result.pull(screen), true);
  assert.deepEqual(gateway.to("POST /api/library/boards/tailles/pull")[0]!.body, {
    source: "acme/templates", version: "abc1234", versions: { "acme/templates": "abc1234", "acme/crew": "def5678" }, repositories: {},
  });
  assert.ok(gateway.to("GET /api/library/boards").length > reads);
  await unmount();
});

test("a pull sends the repository named in each slot of the screen, trimmed", async () => {
  gateway.on("GET /api/library/boards", []);
  gateway.on("POST /api/library/boards/tailles/pull", { word: "tailles", source: "acme/templates", state: "pulled", board: "k7m2qx", update: "" });
  const { result, unmount } = await mountComposable(() => useBoardLibrary());
  const slotted = { ...screen, slots: [{ id: "produit", role: "", default: true }] } as BoardPreview;
  assert.equal(await result.pull(slotted, { produit: " acme/app ", autre: "acme/x" }), true);
  assert.deepEqual((gateway.to("POST /api/library/boards/tailles/pull")[0]!.body as { repositories: unknown }).repositories, { produit: "acme/app" });
  await unmount();
});
