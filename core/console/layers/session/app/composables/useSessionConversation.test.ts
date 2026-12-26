import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { directorVoice } from "../../../../app/utils/persona.ts";
import { gateway, mountComposable, tick, startEach } from "../../../../test/composable.ts";
import { tongueOf } from "../../../../test/i18n.ts";
import { useSessionConversation } from "./useSessionConversation.ts";

startEach(import.meta.url);

const run = (n: number, status: string) => ({ id: `r${n}`, n, status, started_at: "2026-01-01T00:00:00Z", ended_at: null, cost_usd: 0, turns: 1 });
const detail = (status: string, runs: ReturnType<typeof run>[], owner = "") => ({ session: { id: "s1", name: "alpha", status, owner }, runs, messages: [] });
const open = (id = "s1") => mountComposable(() => useSessionConversation(ref(id)));

test("an empty id reads nothing: a session not yet born has no conversation", async () => {
  const { result, unmount } = await open("");
  await tick(6000);
  assert.deepEqual(gateway.calls.filter((c) => c.path.startsWith("/api/sessions")), []);
  assert.equal(result.chat.value, null);
  await result.ready;
  await unmount();
});

/** What the trace says of the runs it was read with. */
const traceOf = (...runs: ReturnType<typeof run>[]) => ({ runs: runs.map(({ id, n, status }) => ({ id, n, status, steps: [] })) });
const traces = () => gateway.to("GET /api/sessions/s1/trace").length;

test("an idle session's trace is read once, with the session, and no more while nothing goes", async () => {
  gateway.on("GET /api/sessions/s1", detail("done", [run(1, "done")]));
  gateway.on("GET /api/sessions/s1/trace", traceOf(run(1, "done")));
  const { unmount } = await open();
  await tick(0);
  await tick(6000);
  assert.equal(traces(), 1);
  await unmount();
});

test("a run that ended between the first two reads has its trace read after it: nothing is live for the trace to follow", async () => {
  gateway.on("GET /api/sessions/s1", detail("done", [run(1, "done")]));
  gateway.on("GET /api/sessions/s1/trace", traceOf(run(1, "running")));
  const { unmount } = await open();
  await tick(0);
  assert.equal(traces(), 2);
  await tick(6000);
  assert.equal(traces(), 2, "nothing goes, nothing read again");
  await unmount();
});

test("a session that answers before its trace waits for it, and does not ask it a second time", async () => {
  let answer: (trace: unknown) => void = () => {};
  gateway.on("GET /api/sessions/s1", detail("done", [run(1, "done")]));
  gateway.on("GET /api/sessions/s1/trace", () => new Promise((done) => { answer = done; }));
  const { result, unmount } = await open();
  await tick(0);
  assert.deepEqual([result.data.value?.session.id, traces()], ["s1", 1]);
  answer(traceOf(run(1, "done")));
  await tick(0);
  assert.equal(traces(), 1);
  await unmount();
});

test("a session that goes is live: its trace is polled", async () => {
  gateway.on("GET /api/sessions/s1", detail("running", [run(1, "running")]));
  gateway.on("GET /api/sessions/s1/trace", traceOf(run(1, "running")));
  const { result, unmount } = await open();
  assert.equal(result.live.value, true);
  await tick(2000);
  assert.equal(traces(), 2, "the first read, and one poll");
  await unmount();
});

test("the trace is read again when a run starts or ends, unless it says so already", async () => {
  gateway.on("GET /api/sessions/s1", detail("done", [run(1, "done")]));
  gateway.on("GET /api/sessions/s1/trace", traceOf(run(1, "done")));
  const { unmount } = await open();
  await tick(0);
  gateway.on("GET /api/sessions/s1", detail("done", [run(1, "done"), run(2, "running")]));
  gateway.on("GET /api/sessions/s1/trace", traceOf(run(1, "done"), run(2, "running")));
  await tick(2000);
  assert.equal(traces(), 2, "a run started");
  gateway.on("GET /api/sessions/s1", detail("done", [run(1, "done"), run(2, "done")]));
  await tick(2000);
  assert.equal(traces(), 3, "a run ended, and the trace was read before");
  await tick(6000);
  assert.equal(traces(), 3);
  await unmount();
});

test("a run that starts and ends between two reads has its trace read again", async () => {
  gateway.on("GET /api/sessions/s1", detail("stopped", []));
  gateway.on("GET /api/sessions/s1/trace", { runs: [] });
  const { unmount } = await open();
  const first = gateway.to("GET /api/sessions/s1/trace").length;
  gateway.on("GET /api/sessions/s1", detail("done", [run(1, "done")]));
  await tick(2000);
  assert.equal(gateway.to("GET /api/sessions/s1/trace").length, first + 1);
  await unmount();
});

test("the persona of the owner and the author of each message are in the chat", async () => {
  const ravel = { id: "lead", name: "Ravel", has_face: true, function: "handler" };
  gateway.on("GET /api/sessions/s1", detail("done", [run(1, "done")], "assignment:1"));
  gateway.on("GET /api/sessions/s1/trace", { runs: [] });
  gateway.on("GET /api/assignments/assignment%3A1/persona", ravel);
  const { result, unmount } = await open();
  assert.deepEqual(result.persona.value, ravel);
  assert.deepEqual(result.chat.value?.persona, ravel);
  await tick(6000);
  assert.equal(gateway.to("GET /api/assignments/assignment%3A1/persona").length, 1, "never read again");
  await unmount();
});

test("a session no assignment owns has a chat with no persona", async () => {
  gateway.on("GET /api/sessions/s1", detail("done", [run(1, "done")], "director"));
  gateway.on("GET /api/sessions/s1/trace", { runs: [] });
  const { result, unmount } = await open();
  assert.equal(result.chat.value?.persona, null);
  await unmount();
});

test("two readers of one id share the data and the timer: a period reads once, not twice", async () => {
  gateway.on("GET /api/sessions/s1", detail("running", [run(1, "running")]));
  gateway.on("GET /api/sessions/s1/trace", { runs: [] });
  const { result, unmount } = await mountComposable(() => [useSessionConversation(ref("s1")), useSessionConversation(ref("s1"))] as const);
  const [one, other] = result;
  assert.deepEqual(one.data.value, other.data.value, "one answer, held under one key");
  const [reads, traces] = [gateway.to("GET /api/sessions/s1").length, gateway.to("GET /api/sessions/s1/trace").length];
  await tick(2000);
  assert.equal(gateway.to("GET /api/sessions/s1").length, reads + 1);
  assert.equal(gateway.to("GET /api/sessions/s1/trace").length, traces + 1);
  await unmount();
});

test("a session that cannot be read says so and draws no chat", async () => {
  gateway.on("GET /api/sessions/s1", () => { throw Object.assign(new Error("gone"), { statusCode: 404 }); });
  const { result, unmount } = await open();
  assert.ok(result.error.value);
  assert.equal(result.chat.value, null);
  await unmount();
});

test("the Director is drawn with their name and image in the chat", async () => {
  const director = { name: "jc", avatar: "jc-1" };
  gateway.on("GET /api/director/persona", director);
  gateway.on("GET /api/sessions/s1", detail("done", [run(1, "done")], "assignment:1"));
  gateway.on("GET /api/sessions/s1/trace", { runs: [] });
  const { result, unmount } = await open();
  assert.deepEqual(result.chat.value?.who?.director, director);
  assert.equal(directorVoice(result.chat.value?.who?.director, tongueOf("fr")).face, "/api/director/avatar?v=jc-1");
  await unmount();
});
