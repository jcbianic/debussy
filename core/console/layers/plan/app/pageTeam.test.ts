// The plan's page is an orchestrator the presenter harness cannot mount, so the wiring of its team's fold is read from its source: a fold is open by itself, and one unwired would pass for open.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

const [script, template] = readFileSync(new URL("./pages/plan/index.vue", import.meta.url), "utf8").split("</script>") as [string, string];

test("the team's fold opens and counts by what is read of the team", () => {
  assert.match(script, /const team = usePlanTeam\(\), teamOpen = team\.open;/);
  const fold = template.match(/<BaseFold\b[^>]*name="plan-team"[^>]*>/)?.[0] ?? "";
  assert.match(fold, /v-model:open="teamOpen"/);
  assert.match(fold, /:count="team\.count\.value"/);
});
