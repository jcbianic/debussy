import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, settle, startEach } from "../../../../test/composable.ts";
import { useSessionTalk } from "./useSessionTalk.ts";

startEach(import.meta.url);

type Send = (text: string, files: File[]) => Promise<unknown>;
const detail = (id: string, said: string[] = []) => ({ session: { id, name: id, status: "done" }, runs: [], messages: said.map((text, i) => ({ id: i + 1, at: "2026-01-01T00:00:00Z", sender: "director", sender_name: "Directeur", body: text, text, state: "delivered", run: null, files: [] })) });
const serve = (id: string) => { gateway.on(`GET /api/sessions/${id}`, detail(id)); gateway.on(`GET /api/sessions/${id}/trace`, { runs: [] }); };
const open = (session = ref("s1"), send?: Send) => mountComposable(() => useSessionTalk(() => session.value, { send: () => send, files: () => true, retitled: () => {}, owner: () => "ravel" }));
/** The gateway holds its answer to the message until `answer`, or refuses it with `refuse`. */
const hold = (id = "s1") => {
  let answer!: () => void, refuse!: () => void;
  const held = new Promise((yes, no) => { answer = () => yes({ ok: true }); refuse = () => no(gateway.failure(409, "session archivée")); });
  gateway.on(`POST /api/sessions/${id}/messages`, () => held);
  return { answer: () => answer(), refuse: () => refuse() };
};
const note = () => new File(["bonjour"], "n.txt");

test("the field empties as the message leaves: the thread may draw it before the send is answered", async () => {
  serve("s1");
  const { answer } = hold();
  const { result, unmount } = await open();
  result.text.value = "bonjour";
  result.files.value = [note()];
  const going = result.submit();
  await settle();
  gateway.on("GET /api/sessions/s1", detail("s1", ["bonjour"]));
  await result.refresh();   // what the change stream asks (ADR 0087), the send still unanswered
  assert.equal(result.data.value?.messages.length, 1, "the message is in the thread");
  assert.equal(result.sending.busy.value, true);
  assert.equal(result.text.value, "");
  assert.deepEqual(result.files.value, []);
  answer();
  assert.equal(await going, true);
  assert.deepEqual(gateway.to("POST /api/sessions/s1/messages").map((c) => c.body), [{ text: "bonjour", files: [{ name: "n.txt", data: "Ym9uam91cg==" }] }]);
  await unmount();
});

test("what is written while a message goes stays in the field once it is answered", async () => {
  serve("s1");
  const { answer } = hold();
  const { result, unmount } = await open();
  result.text.value = "bonjour";
  const going = result.submit();
  await settle();
  result.text.value = "et aussi";
  answer();
  await going;
  assert.equal(result.text.value, "et aussi");
  await unmount();
});

test("a refused message comes back in the field with its files, before what was written since", async () => {
  serve("s1");
  const { refuse } = hold();
  const { result, unmount } = await open();
  const [first, second] = [note(), note()];
  result.text.value = "bonjour";
  result.files.value = [first];
  const going = result.submit();
  await settle();
  result.text.value = "et aussi";
  result.files.value = [second];
  refuse();
  assert.equal(await going, false);
  assert.equal(result.sending.failure.value, "session archivée");
  assert.equal(result.text.value, "bonjour\n\net aussi");
  assert.deepEqual(result.files.value, [first, second]);
  await unmount();
});

test("a refused message comes back as it was when nothing was written since, sent by the owner's route too", async () => {
  serve("s1");
  const { result, unmount } = await open(ref("s1"), async () => { throw gateway.failure(409, "steward absent"); });
  result.text.value = " bonjour\n";
  assert.equal(await result.submit(), false);
  assert.equal(result.sending.failure.value, "steward absent");
  assert.equal(result.text.value, " bonjour\n");
  assert.deepEqual(result.files.value, []);
  await unmount();
});

test("a message refused after the reader went to another session comes back in its own field", async () => {
  serve("s1");
  serve("s2");
  const { refuse } = hold();
  const session = ref("s1");
  const { result, unmount } = await open(session);
  result.text.value = "pour s1";
  const going = result.submit();
  await settle();
  session.value = "s2";
  await settle();
  refuse();
  await going;
  assert.equal(result.sending.failure.value, "session archivée");
  assert.equal(result.text.value, "", "the other session's field is not touched");
  session.value = "s1";
  await settle();
  assert.equal(result.text.value, "pour s1");
  await unmount();
});
