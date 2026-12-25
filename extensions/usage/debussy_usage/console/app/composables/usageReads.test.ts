import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, startEach } from "../../../../../../core/console/test/composable.ts";
import { useUsageApi } from "./useUsageApi.ts";
import { usageReads } from "./usageReads.ts";

startEach(import.meta.url);

test("where fewer days are kept than the window's, which the gateway refuses (422), a single one is read; any other failure is the read's", async () => {
  const { result, unmount } = await mountComposable(() => usageReads(useUsageApi()));
  gateway.on("GET /api/usage/digest", ({ query }: { query?: { days?: number } }) => { if (query!.days === 7) throw gateway.failure(422, "une fenêtre de 1 à 3 jours"); return { days: query!.days }; });
  assert.deepEqual([await result.digest("3"), await result.digest("7")], [{ days: 3 }, { days: 1 }]);
  gateway.on("GET /api/usage/digest", () => { throw gateway.failure(500, "le fichier du jour ne se lit pas"); });
  await assert.rejects(result.digest("7"), /le fichier du jour ne se lit pas/);
  await unmount();
});
