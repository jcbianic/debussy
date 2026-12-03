// The panel to talk to the author of a version, on the fake gateway: the Session layer's region reads the author's session and sends to its messages; the field
// begins with what the page gives (`prefill`), and what the Director wrote is theirs to keep.
import { test } from "node:test";
import assert from "node:assert/strict";
import { nextTick } from "vue";
import { mount } from "../../../../../test/mount.ts";
import { gateway, settle, startEach } from "../../../../../test/composable.ts";
import ArtifactTalk from "./ArtifactTalk.vue";

startEach(import.meta.url);

const serve = (session: Record<string, unknown> = {}) => {
  gateway.on("GET /api/sessions/a1", { session: { id: "a1", name: "bach", status: "idle", owner: "director", ...session }, runs: [], messages: [] });
  gateway.on("GET /api/sessions/a1/trace", { runs: [] });
  gateway.on("POST /api/sessions/a1/messages", { ok: true });
};
const open = async (more = {}, session = {}) => {
  serve(session);
  const m = await mount(ArtifactTalk, { name: "bach", session: "a1", prefill: "À propos de la version 2.", open: true, ...more });
  await settle();
  return m;
};
const field = () => document.querySelector("textarea[data-test=artifact-talk-tell]") as HTMLTextAreaElement;
const write = async (text: string) => { field().value = text; field().dispatchEvent(new Event("input")); await nextTick(); };
const send = async () => { document.querySelector("form[data-test=composer]")!.dispatchEvent(new Event("submit", { cancelable: true })); await settle(); };

test("opened, it reads the author's session and the field begins with the prefill", async () => {
  await open();
  assert.equal(gateway.to("GET /api/sessions/a1").length, 1);
  assert.equal(field().value, "À propos de la version 2.");
});

test("a closed panel reads nothing", async () => {
  await open({ open: false });
  assert.equal(gateway.to("GET /api/sessions/a1").length, 0);
});

test("what the Director wrote is not replaced by the prefill when the panel opens again", async () => {
  const { set } = await open();
  await write("ma propre question");
  await set({ open: false });
  await settle();
  await set({ open: true });
  await settle();
  assert.equal(field().value, "ma propre question");
});

test("sending posts to the author's messages, and nothing goes before", async () => {
  await open();
  assert.equal(gateway.to("POST /api/sessions/a1/messages").length, 0);
  await send();
  assert.deepEqual(gateway.to("POST /api/sessions/a1/messages")[0]!.body, { text: "À propos de la version 2.", files: [] });
});

test("an archived author says that a message wakes it", async () => {
  await open({}, { archived: true });
  assert.ok(document.querySelector("[data-test=artifact-talk-archived]"));
});

test("it tells the page the author is archived while it is open, so the rail can say a message wakes it, and no more once closed", async () => {
  const { emitted, set } = await open({}, { archived: true });
  assert.deepEqual(emitted.archived?.at(-1), [true]);
  await set({ open: false });
  await settle();
  assert.deepEqual(emitted.archived?.at(-1), [false]);
});
