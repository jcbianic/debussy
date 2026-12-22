import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, nuxt, startEach } from "../../../../test/composable.ts";
import type { AgentConnectors } from "../utils/agentConnectors.ts";
import { useAgentConnect } from "./useAgentConnect.ts";

startEach(import.meta.url);

const held = (declared: string[] | null, more: Partial<AgentConnectors> = {}) => ({ declared, unread: false, strict: null, mode: declared == null ? "account" : declared.length ? "strict" : "none", ...more }) as AgentConnectors;
const PLAN = { account: 3, never_called: 1, lost: 2, used: 1, keeps: [{ server: "github", ok: 2, ko: 0, called: true, kept: false, absent: [] }, { server: "linear", ok: 0, ko: 0, called: false, kept: false, absent: [] }], loses: [{ server: "notion", ok: 4, ko: 0, to_define: true }] };
const setup = async (connectors: AgentConnectors) => {
  gateway.on("PATCH /api/agents/lead", () => ({ agent: "lead" }));
  gateway.on("GET /api/agents/lead/strict", () => PLAN);
  let done = 0;
  const mounted = await mountComposable(() => useAgentConnect(ref("lead"), ref("Ravel"), ref(connectors), async () => { done++; }));
  return { ...mounted, done: () => done };
};
const patches = () => gateway.to("PATCH /api/agents/lead").map((c) => c.body);

test("on an agent with a strict key, attaching sends connect alone, then reads again and says it at the next mission", async () => {
  const { result, unmount, done } = await setup(held(["github"]));
  assert.equal(await result.attach(["linear"]), true);
  assert.deepEqual(patches(), [{ connect: ["linear"] }]);
  assert.equal(done(), 1);
  assert.match(nuxt.toasts[0]!.title, /linear attaché à Ravel · prochaine mission/);
  await unmount();
});

test("an attach or a detach says so in a toast without an Annuler: only the passage to strict has one", async () => {
  const { result, unmount } = await setup(held(["github"]));
  await result.attach(["linear"]);
  await result.detach(["github"]);
  assert.deepEqual(patches(), [{ connect: ["linear"] }, { disconnect: ["github"] }]);
  assert.deepEqual(nuxt.toasts.map((t) => t.actions), [undefined, undefined]);
  await unmount();
});

test("with `mcp = []` the attach is direct, without a warning", async () => {
  const { result, unmount } = await setup(held([]));
  await result.attach(["github"]);
  assert.deepEqual(patches(), [{ connect: ["github"] }]);
  assert.equal(result.strict.value, null);
  await unmount();
});

test("with no key, attaching opens the strict dialog and writes nothing; cancelling writes nothing either", async () => {
  const { result, unmount } = await setup(held(null, { strict: PLAN }));
  assert.equal(await result.attach(["linear"]), false);
  assert.deepEqual(result.strict.value, { asked: ["linear"], picked: ["linear", "github"], plan: PLAN });
assert.deepEqual(gateway.to("GET /api/agents/lead/strict").map((c) => c.query), [{ keep: ["linear", "github"] }]);
  result.cancelStrict();
  assert.equal(result.strict.value, null);
  assert.deepEqual(patches(), []);
  await unmount();
});

test("confirming sends connect and strict; the toast's Annuler sends account", async () => {
  const { result, unmount } = await setup(held(null, { strict: PLAN }));
  await result.attach(["linear"]);
  await result.pick(["linear"]);
  assert.deepEqual(gateway.to("GET /api/agents/lead/strict").at(-1)!.query, { keep: ["linear"] });
  assert.equal(await result.confirmStrict(), true);
  assert.deepEqual(patches(), [{ connect: ["linear"], strict: true }]);
  assert.equal(result.strict.value, null);
  await nuxt.toasts[0]!.actions![0]!.onClick!();
  assert.deepEqual(patches()[1], { account: true });
  await unmount();
});

test("a refusal is the failure, the dialog stays open and nothing is read again", async () => {
  gateway.on("PATCH /api/agents/lead", () => { throw gateway.failure(422, "serveur non défini"); });
  gateway.on("GET /api/agents/lead/strict", () => PLAN);
  let done = 0;
  const { result, unmount } = await mountComposable(() => useAgentConnect(ref("lead"), ref("Ravel"), ref(held(null, { strict: PLAN as never })), async () => { done++; }));
  await result.attach(["linear"]);
  assert.equal(await result.confirmStrict(), false);
  assert.ok(result.failure.value);
  assert.notEqual(result.strict.value, null);
  assert.equal(done, 0);
  assert.equal(nuxt.toasts.length, 0);
  await unmount();
});

test("633:C7 the toast's Annuler is confirmed, in its place; one that failed is not", async () => {
  const { result, unmount } = await setup(held(["github"]));
  await result.toNone();
  gateway.on("PATCH /api/agents/lead", () => { throw gateway.failure(422, "serveur non défini"); });
  await nuxt.toasts[0]!.actions![0]!.onClick!();
  assert.equal(nuxt.toasts.length, 1);
  gateway.on("PATCH /api/agents/lead", { agent: "lead" });
  await nuxt.toasts[0]!.actions![0]!.onClick!();
  assert.deepEqual(nuxt.toasts.filter((t) => t.open !== false).map((t) => t.title), ["Changement annulé."]);
  await unmount();
});

test("633:C8 a later write, even without a button, takes the earlier « Annuler » off", async () => {
  const { result, unmount } = await setup(held(["github"]));
  await result.toNone();
  await result.attach(["linear"]);
  assert.deepEqual(nuxt.toasts.filter((t) => t.open !== false).map((t) => t.actions), [undefined]);
  await unmount();
});

test("633:C7 the toast's Annuler undoes the agent it wrote on, not the one looked at when it is clicked", async () => {
  gateway.on("PATCH /api/agents/lead", () => ({ agent: "lead" }));
  gateway.on("PATCH /api/agents/other", () => ({ agent: "other" }));
  const id = ref("lead");
  const { result, unmount } = await mountComposable(() => useAgentConnect(id, ref("Ravel"), ref(held(["github"]))));
  await result.toNone();
  id.value = "other";
  await nuxt.toasts[0]!.actions![0]!.onClick!();
  assert.deepEqual(patches(), [{ disconnect: ["github"] }, { connect: ["github"] }]);
  assert.deepEqual(gateway.to("PATCH /api/agents/other"), []);
  await unmount();
});
