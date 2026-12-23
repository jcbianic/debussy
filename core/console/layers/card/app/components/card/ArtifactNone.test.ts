import { test } from "node:test";
import assert from "node:assert/strict";
import { inLanguage } from "../../../../../test/i18n.ts";
import { mount } from "../../../../../test/mount.ts";
import ArtifactNone from "./ArtifactNone.vue";

test("a type the card has no artifact of is named, with the way back to the card (UX 39)", async () => {
  const { find } = await mount(ArtifactNone, { card: 5, type: "nope" });
  assert.match(find("[data-test=artifact-none]")!.textContent!, /Cette carte n'a pas d'artefact « nope »/);
  const back = find("[data-test=artifact-none-back]")!;
  assert.deepEqual([back.textContent!.trim(), back.getAttribute("href")], ["Retour à la carte", "/cards/5"]);
  await inLanguage("en", async () => {
    assert.match((await mount(ArtifactNone, { card: 5, type: "nope" })).find("[data-test=artifact-none]")!.textContent!, /This card has no “nope” artifact/);
  });
});
