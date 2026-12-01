import { test } from "node:test";
import assert from "node:assert/strict";
import { mountComposable, startEach } from "../../../../../../core/console/test/composable.ts";
import { inLanguage } from "../../../../../../core/console/test/i18n.ts";
import { useUsageSay } from "./useUsageSay.ts";

startEach(import.meta.url);

test("a surface's sent and abandoned drafts each agree with their number, in French", async () => {
  const { result, unmount } = await mountComposable(useUsageSay);
  assert.equal(result.surface(1, 1, 50), "1 envoyée · 1 abandonnée, 50 %");
  assert.equal(result.surface(65, 3, 4), "65 envoyées · 3 abandonnées, 4 %");
  assert.equal(result.surface(0, 0, 0), "0 envoyée · 0 abandonnée, 0 %");
  await unmount();
});

test("and in English", async () => {
  const { result, unmount } = await mountComposable(useUsageSay);
  await inLanguage("en", async () => {
    assert.equal(result.surface(1, 1, 50), "1 sent · 1 abandoned, 50 %");
    assert.equal(result.surface(65, 3, 4), "65 sent · 3 abandoned, 4 %");
  });
  await unmount();
});

test("visits and commands keep their words", async () => {
  const { result, unmount } = await mountComposable(useUsageSay);
  assert.equal(result.visits(1), "1 visite");
  assert.equal(result.visits(2), "2 visites");
  assert.equal(result.command(5, 3, 2), "5 · 3 touche, 2 palette");
  await unmount();
});
