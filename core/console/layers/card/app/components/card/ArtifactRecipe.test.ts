import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import ArtifactRecipe from "./ArtifactRecipe.vue";

test("says the recipe, the job linked to the queue and the commit", async () => {
  const { find } = await mount(ArtifactRecipe, { recipeLabel: "Parcours réel", job: 412, commit: "3f9c2e1abcdef" });
  assert.equal(find("[data-test=artifact-recipe]")!.textContent!.replace(/\s+/g, " ").trim(), "par la recette Parcours réel · job #412 · 3f9c2e1");
  assert.equal(find("[data-test=artifact-recipe-job]")!.getAttribute("href"), "/observability/queue?job=412");
});
