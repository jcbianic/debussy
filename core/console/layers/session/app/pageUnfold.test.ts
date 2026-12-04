// 341:B1 — the session's page is an orchestrator the presenter harness cannot mount (it reads, acts and awaits Nuxt), so its wiring is read from its source, as the board's
// page setup is (layers/board/app/pageSetup.test.ts): the chat it draws sits in the region that reads whole texts, and takes from it what it needs to unfold. The unfolding
// itself, from the chat down to the click, is tested where the same wiring is mounted (components/session/Unfold.test.ts: ThreadPane, Inspect).
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

const template = readFileSync(new URL("./pages/observability/sessions/[key].vue", import.meta.url), "utf8").split("</script>")[1]!;
const tag = (name: string) => template.match(new RegExp(`<${name}\\b[^>]*>`))?.[0] ?? "";

test("the session's page draws its conversation inside the region that reads whole texts, and wires unfold and retry to it", () => {
  const region = tag("SessionVerbatimRegion");
  assert.match(region, /v-slot="\{[^}]*\breads\b[^}]*\bread\b[^}]*\bretry\b[^}]*\}"/);
  assert.match(region, /:session="data\.session\.id"/);
  assert.ok(template.indexOf("<SessionVerbatimRegion") < template.indexOf("<SessionChat"), "SessionChat is inside the region");
  assert.ok(template.indexOf("</SessionChat>") < template.indexOf("</SessionVerbatimRegion>"));
  const chat = tag("SessionChat");
  assert.match(chat, /:reads="reads"/);
  assert.match(chat, /@unfold="read"/);
  assert.match(chat, /@retry="retry"/);
});
