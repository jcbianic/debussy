import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, nuxt, settle, shallowRef, startEach, tick } from "../../../../test/composable.ts";
import { LEDGER } from "../../../../app/utils/polling.ts";
import { useBoardReleases } from "./useBoardReleases.ts";

startEach(import.meta.url);

const RELEASES = { board: "flux", tags: ["v1"], cards: { 1: "v1" }, answered: true, read_at: "2026-11-20T10:00:00Z" };

test("nothing is read while the lens is closed, and the browser reads the releases once it opens", async () => {
  gateway.on("GET /api/cards/board/flux/releases", RELEASES);
  const wanted = shallowRef(false);
  const { result, unmount } = await mountComposable(() => useBoardReleases(shallowRef("flux"), () => wanted.value));
  await tick(600_000);
  assert.equal(gateway.to("GET /api/cards/board/flux/releases").length, 0);
  assert.equal(result.releases.value, null);
  wanted.value = true;
  await settle();
  assert.deepEqual(result.releases.value, RELEASES);
  assert.equal(nuxt.options.get("board-releases:flux")?.server, false, "no page waits for GitHub at the server");
  await unmount();
});

test("the releases are not read again when the ledger moves", async () => {
  gateway.on("GET /api/cards/board/flux/releases", RELEASES);
  const { unmount } = await mountComposable(() => useBoardReleases(shallowRef("flux"), () => true));
  try {
    await settle();
    const first = gateway.to("GET /api/cards/board/flux/releases").length;
    LEDGER.said("g:1");
    await tick(0);
    LEDGER.said("g:2");
    await tick(0);
    assert.equal(gateway.to("GET /api/cards/board/flux/releases").length, first);
  } finally {
    LEDGER.lost();
    await unmount();
  }
});

test("a gateway that fails leaves the releases empty and says why", async () => {
  const { result, unmount } = await mountComposable(() => useBoardReleases(shallowRef("flux"), () => true));
  await settle();
  assert.equal(result.releases.value, null);
  assert.notEqual(result.failure.value, "");
  await unmount();
});
