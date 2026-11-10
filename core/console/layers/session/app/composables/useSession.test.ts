import { test, beforeEach, afterEach } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, nuxt, settle, start, stop, tick } from "../../../../test/composable.ts";
import { useSession } from "./useSession.ts";

beforeEach(start);
afterEach(stop);

const run = (n: number, status: string) => ({ id: `r${n}`, n, status, started_at: "2026-01-01T00:00:00Z", ended_at: null, cost_usd: 0, turns: 1 });
const detail = (status: string, runs: ReturnType<typeof run>[]) => ({ session: { id: "s1", name: "alpha", status }, runs, messages: [] });
const open = () => mountComposable(() => useSession(ref("s1")));

test("the trace is read again when a run starts or ends, not on every tick of an idle session", async () => {
  gateway.on("GET /api/sessions/s1", detail("done", [run(1, "done")]));
  gateway.on("GET /api/sessions/s1/trace", { runs: [] });
  const { unmount } = await open();
  assert.equal(gateway.to("GET /api/sessions/s1/trace").length, 1);

  await tick(2000);
  assert.equal(gateway.to("GET /api/sessions/s1/trace").length, 1, "nothing changed, nothing read again");

  gateway.on("GET /api/sessions/s1", detail("done", [run(1, "done"), run(2, "running")]));
  await tick(2000);
  assert.equal(gateway.to("GET /api/sessions/s1/trace").length, 2, "a run started");

  gateway.on("GET /api/sessions/s1", detail("done", [run(1, "done"), run(2, "done")]));
  await tick(2000);
  assert.equal(gateway.to("GET /api/sessions/s1/trace").length, 3, "a run ended");
  await unmount();
});

test("a session that goes is live, and its trace is polled", async () => {
  gateway.on("GET /api/sessions/s1", detail("running", [run(1, "running")]));
  gateway.on("GET /api/sessions/s1/trace", { runs: [] });
  const { result, unmount } = await open();
  assert.equal(result.live.value, true);
  await tick(2000);
  assert.equal(gateway.to("GET /api/sessions/s1/trace").length, 2);
  await unmount();
});

test("a message sent is told, the draft cleared and the session read again; a refusal stays with the send", async () => {
  gateway.on("GET /api/sessions/s1", detail("done", [run(1, "done")]));
  gateway.on("GET /api/sessions/s1/trace", { runs: [] });
  gateway.on("POST /api/sessions/s1/messages", { ok: true });
  const { result, unmount } = await open();

  result.draft.value = "bonjour";
  const before = gateway.to("GET /api/sessions/s1").length;
  assert.equal(await result.send(), true);
  assert.deepEqual(gateway.to("POST /api/sessions/s1/messages")[0]!.body, { text: "bonjour", files: [] });
  assert.equal(result.draft.value, "");

  assert.equal(gateway.to("GET /api/sessions/s1").length, before + 1);

  result.files.value = [new File(["bonjour"], "n.txt")];  // a file goes along in base64, and is forgotten once sent
  assert.equal(await result.send(), true);
  assert.deepEqual(gateway.to("POST /api/sessions/s1/messages")[1]!.body, { text: "", files: [{ name: "n.txt", data: "Ym9uam91cg==" }] });
  assert.deepEqual(result.files.value, []);

  gateway.on("POST /api/sessions/s1/messages", () => { throw gateway.failure(409, "session archivée"); });
  result.draft.value = "encore";
  assert.equal(await result.send(), false);
  assert.equal(result.sending.failure.value, "session archivée");
  assert.equal(result.draft.value, "encore", "a refused draft is kept");
  assert.equal(result.stopping.failure.value, "");
  assert.equal(result.archiving.failure.value, "");
  assert.equal(result.annotating.failure.value, "");
  assert.equal(result.sending.busy.value, false);
  await unmount();
});

test("each act has its own failure: another act succeeding does not show, nor clear, the failure of the first", async () => {
  gateway.on("GET /api/sessions/s1", detail("running", [run(1, "running")]));
  gateway.on("GET /api/sessions/s1/trace", { runs: [] });
  gateway.on("POST /api/sessions/s1/stop", () => { throw gateway.failure(409, "rien ne tourne"); });
  gateway.on("POST /api/sessions/s1/annotate", { id: "s1" });
  const { result, unmount } = await open();

  assert.equal(await result.stop(), false);
  assert.equal(await result.annotate("nouveau titre"), true);
  assert.deepEqual(gateway.to("POST /api/sessions/s1/annotate")[0]!.body, { title: "nouveau titre" });
  assert.equal(result.stopping.failure.value, "rien ne tourne");
  assert.equal(result.annotating.failure.value, "");
  await unmount();
});

test("an act is busy while it goes", async () => {
  gateway.on("GET /api/sessions/s1", detail("running", [run(1, "running")]));
  gateway.on("GET /api/sessions/s1/trace", { runs: [] });
  gateway.on("POST /api/sessions/s1/stop", { ok: true });
  const { result, unmount } = await open();
  const going = result.stop();
  assert.equal(result.stopping.busy.value, true);
  assert.equal(result.sending.busy.value, false);
  await going;
  assert.equal(result.stopping.busy.value, false);
  await unmount();
});

test("archiving takes the Director back to the sessions", async () => {
  gateway.on("GET /api/sessions/s1", detail("done", [run(1, "done")]));
  gateway.on("GET /api/sessions/s1/trace", { runs: [] });
  gateway.on("POST /api/sessions/s1/archive", { ok: true });
  const { result, unmount } = await open();
  await result.archive();
  await settle();
  assert.deepEqual(nuxt.navigations, ["/sessions"]);
  await unmount();
});
