// A rename changes the address of the lot's page: Nuxt must keep the page (its focus, its lit name, its notices), so the page's `key` names the board alone.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

const script = readFileSync(new URL("./pages/boards/[id]/lots/[lot].vue", import.meta.url), "utf8").split("</script>")[0]!;

test("665:C2 the lot's page is keyed by the board, never by the lot's name", () => {
  const key = script.match(/definePageMeta\(\{.*?\bkey: (.*?) \}\);/s)?.[1];
  assert.ok(key, "the page declares its key");
  assert.match(key, /params\.id/);
  assert.doesNotMatch(key, /params\.lot|path|fullPath/);
});

// Keyed by the board, the page keeps its regions from a lot to another: the conversations' one holds what is being written to a lot's steward.
test("665:C2 the conversations are drawn anew for each lot, so that nothing written to one follows to another", () => {
  assert.match(readFileSync(new URL("./pages/boards/[id]/lots/[lot].vue", import.meta.url), "utf8"), /<BoardLotTalkRegion :key="name" /);
});
