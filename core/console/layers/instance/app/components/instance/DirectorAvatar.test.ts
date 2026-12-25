import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import DirectorAvatar from "./DirectorAvatar.vue";

const props = (o: Record<string, unknown> = {}) => ({ persona: { name: "jc", has_avatar: false }, stamp: 0, sending: false, removing: false, failure: "", ...o });

test("without an image: their initial and their name, and nothing to remove", async () => {
  const { find } = await mount(DirectorAvatar, props());
  assert.equal(find("[data-test=director-name]")!.textContent, "jc");
  assert.equal(find("img"), null);
  assert.equal(find("b")!.textContent, "J");
  assert.equal(find("[data-test=director-avatar-remove]"), null);
});

test("with an image: it is drawn at the header's address, then at another after each act, and it can be removed", async () => {
  const { find, set, emitted } = await mount(DirectorAvatar, props({ persona: { name: "Directeur", has_avatar: true } }));
  assert.equal(find("img")!.getAttribute("src"), "/api/director/avatar");
  await set({ stamp: 1 });
  assert.equal(find("img")!.getAttribute("src"), "/api/director/avatar?v=1");
  await set({ stamp: 2 });
  assert.equal(find("img")!.getAttribute("src"), "/api/director/avatar?v=2");
  (find("[data-test=director-avatar-remove]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.remove, [[]]);
});

test("an image picked is emitted, and the picker emptied for the next one", async () => {
  const { find, emitted } = await mount(DirectorAvatar, props());
  const input = find("[data-test=director-avatar-file]") as HTMLInputElement;
  assert.match(input.accept, /image\/webp/);
  const image = new File(["x"], "moi.png", { type: "image/png" });
  Object.defineProperty(input, "files", { value: [image], configurable: true });
  input.dispatchEvent(new Event("change"));
  assert.deepEqual(emitted.send, [[image]]);
  Object.defineProperty(input, "files", { value: [], configurable: true });
  input.dispatchEvent(new Event("change"));
  assert.equal(emitted.send!.length, 1);
});

test("a failure is said", async () => {
  const { find } = await mount(DirectorAvatar, props({ failure: "image invalide" }));
  assert.match(find("section")!.textContent!, /image invalide/);
});
