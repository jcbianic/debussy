import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, nuxt, startEach } from "../../../../test/composable.ts";
import { useDirectorSpeaker } from "../../../../app/composables/useDirectorSpeaker.ts";
import { useInstanceAvatar } from "./useInstanceAvatar.ts";

startEach(import.meta.url);

const jc = (avatar: string) => ({ key: "director:jc", name: "jc", avatar });
const reads = () => gateway.to("GET /api/director/persona").length;
/** The gateway's, whose image each write replaces: the versions it is written at, in order. */
function keeping(avatar: string, ...next: string[]) {
  const writes: unknown[] = [];
  gateway.on("GET /api/director/persona", () => jc(avatar));
  const written = ({ method, query }: { method: string; query?: Record<string, unknown> }) => { writes.push([method, query?.v]); return jc(avatar = method === "PUT" ? next.shift()! : ""); };
  for (const method of ["PUT", "DELETE"]) gateway.on(`${method} /api/director/avatar`, written);
  return writes;
}

test("the Director's image, set, changed then removed, is what the header draws too; each is written at the address of the one it replaces", async () => {
  const writes = keeping("", "jc-1", "jc-2");
  const header = await mountComposable(() => useDirectorSpeaker());
  const { result, unmount } = await mountComposable(() => useInstanceAvatar());
  const drawn = () => [header.result.director.value?.avatar, result.persona.value?.avatar];
  assert.deepEqual(drawn(), ["", ""]);
  const image = new Blob(["x"], { type: "image/png" });
  assert.equal(await result.send(image), true);
  assert.deepEqual(drawn(), ["jc-1", "jc-1"]);
  assert.equal(await result.send(image), true);
  assert.deepEqual(drawn(), ["jc-2", "jc-2"]);
  assert.equal(await result.remove(), true);
  assert.deepEqual(drawn(), ["", ""]);
  assert.deepEqual(writes, [["PUT", ""], ["PUT", "jc-1"], ["DELETE", "jc-2"]]);
  await unmount();
  await header.unmount();
});

test("an image that is refused is said, and the one there kept", async () => {
  keeping("jc-1");
  gateway.on("PUT /api/director/avatar", () => { throw gateway.failure(422, "image invalide"); });
  const { result, unmount } = await mountComposable(() => useInstanceAvatar());
  assert.equal(await result.send(new Blob(["x"], { type: "image/gif" })), false);
  assert.match(result.sendFailure.value, /image invalide/);
  assert.equal(result.persona.value?.avatar, "jc-1");
  await unmount();
});

test("a page reached by a link asks again for the image, which may have changed elsewhere, and the header follows; one its server drew asks nothing", async () => {
  keeping("jc-1");
  const header = await mountComposable(() => useDirectorSpeaker());
  nuxt.hydrating = true;
  await (await mountComposable(() => useInstanceAvatar())).unmount();
  assert.equal(reads(), 1);
  nuxt.hydrating = false;
  keeping("jc-2");   // by `debussy director avatar`
  const { unmount } = await mountComposable(() => useInstanceAvatar());
  assert.equal(reads(), 2);
  assert.equal(header.result.director.value?.avatar, "jc-2");
  await unmount();
  await header.unmount();
});

test("a page no server drew reads who the Director is once, with its header", async () => {
  keeping("jc-1");
  const { result, unmount } = await mountComposable(() => ({ header: useDirectorSpeaker(), page: useInstanceAvatar() }));
  assert.deepEqual([reads(), result.header.director.value?.avatar, result.page.persona.value?.avatar], [1, "jc-1", "jc-1"]);
  await unmount();
});
