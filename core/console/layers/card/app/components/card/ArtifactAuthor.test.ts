import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import ArtifactAuthor from "./ArtifactAuthor.vue";

test("a session author is named, and the button asks to talk to it", async () => {
  const { find, emitted } = await mount(ArtifactAuthor, { name: "cadrage", kind: "session" });
  assert.equal(find("[data-test=artifact-author-name]")?.textContent, "cadrage");
  (find("[data-test=artifact-author-discuss]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.discuss, [[]]);
  assert.ok(find("[data-test=artifact-author-archived]") === null);
});

test("an archived author says it will be woken", async () => {
  const { find } = await mount(ArtifactAuthor, { name: "cadrage", kind: "session", archived: true });
  assert.match(find("[data-test=artifact-author-archived]")?.textContent ?? "", /l'envoi la réveille/);
});

test("no button for the director or the engine: nobody to talk to", async () => {
  for (const kind of ["director", "engine"]) {
    const { find } = await mount(ArtifactAuthor, { name: kind, kind });
    assert.ok(find("[data-test=artifact-author-discuss]") === null, kind);
    assert.ok(find("[data-test=artifact-author-none]") !== null, kind);
  }
});
