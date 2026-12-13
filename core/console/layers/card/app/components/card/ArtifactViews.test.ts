import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { FRAMING } from "../../../test/fixtures.ts";
import ArtifactViews from "./ArtifactViews.vue";

const REVISION = { against: 1, added: 1, removed: 1, rows: [] };
const props = (more = {}) => ({ shelf: FRAMING, deposit: FRAMING.versions[1]!.deposits[0], ...more });

test("a markdown offers Formaté and Source, and a choice is the model's", async () => {
  const { findAll, emitted } = await mount(ArtifactViews, props({ read: { lines: ["# Cadrage"], revision: null } }));
  assert.deepEqual(findAll(".segmented button").map((b) => b.textContent!.trim()), ["Formaté", "Source"]);
  (findAll(".segmented button")[1] as HTMLButtonElement).click();
  assert.deepEqual(emitted["update:modelValue"], [["source"]]);
});

test("a version with a revision offers Changements with its counts; a form read as a whole offers nothing", async () => {
  const withRevision = await mount(ArtifactViews, props({ read: { lines: ["# Cadrage"], revision: REVISION } }));
  assert.deepEqual(withRevision.findAll(".segmented button").map((b) => b.textContent!.replace(/\s+/g, " ").trim()), ["Formaté", "Source", "Changements +1 −1"]);
  const whole = await mount(ArtifactViews, props({ shelf: { ...FRAMING, form: "questionnaire" } }));
  assert.equal(whole.findAll(".segmented").length, 0);
});
