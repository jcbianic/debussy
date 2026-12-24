import { test } from "node:test";
import assert from "node:assert/strict";
import { mountComposable, gateway, nuxt, settle, startEach } from "../../../../test/composable.ts";
import { CHANGES, SOURCE, detail } from "../../test/fixtures.ts";
import { useCardDiffRead } from "./useCardDiffRead.ts";

startEach(import.meta.url);

const line = (kind: string, id: number) => ({ id, kind, owner: "card:42", at: "", actor: "director", actor_name: "", text: "", role: "keeps", tone: "calm", weight: "none", state: "", state_label: "", label: "", files: [], data: {} }) as never;

test("527:C4 a validation of a walkthrough step (a line `walk`) does not make the diff stale, a line of another kind does", async () => {
  let journal: unknown[] = [];
  gateway.on("GET /api/cards/42", () => detail({ journal: [...journal] as never }));
  gateway.on("GET /api/cards/42/diff", { card: 42, branch: "card-42", files: CHANGES, sources: [SOURCE], outdated: [] });
  const { result, unmount } = await mountComposable(() => useCardDiffRead(() => "42"));
  await settle();
  assert.equal(result.stale.value, false);
  journal = [line("walk", 1)];
  await result.reread();
  await settle();
  assert.equal(result.stale.value, false, "a validation changes nothing of the branch");
  journal = [line("walk", 1), line("comment", 2)];
  await result.reread();
  await settle();
  assert.equal(result.stale.value, true);
  await unmount();
});

test("the server reads the diff on the page its tab opens alone, the browser elsewhere", async () => {
  gateway.on("GET /api/cards/42", detail({}));
  gateway.on("GET /api/cards/42/diff", { card: 42, branch: "card-42", files: CHANGES, sources: [SOURCE], outdated: [] });
  const at = async (query: Record<string, string>) => {
    nuxt.route.query = query;
    const { unmount } = await mountComposable(() => useCardDiffRead(() => "42"));
    await unmount();
    return nuxt.options.get("card-diff-42")?.server;
  };
  assert.deepEqual([await at({ vue: "diff" }), await at({}), await at({ vue: "metrics" })], [true, false, false]);
});
