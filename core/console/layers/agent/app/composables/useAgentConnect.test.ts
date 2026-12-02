import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, nuxt, settle, startEach } from "../../../../test/composable.ts";
import type { AgentConnectors } from "../utils/agentConnectors.ts";
import { useAgentConnect } from "./useAgentConnect.ts";

startEach(import.meta.url);

const held = (declared: string[] | null, more: Partial<AgentConnectors> = {}) => ({ declared, unread: false, strict: null, ...more }) as AgentConnectors;
const PLAN = { account: 3, never_called: 1, keeps: [{ server: "github", ok: 2, ko: 0, called: true, absent: [] }, { server: "linear", ok: 0, ko: 0, called: false, absent: [] }], loses: [{ server: "notion", ok: 4, ko: 0, to_define: true }] };
const setup = async (connectors: AgentConnectors) => {
  gateway.on("PATCH /api/agents/lead", () => ({ agent: "lead" }));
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

test("the toast's Annuler undoes it: a detach sends the inverse connect, an attach the disconnect", async () => {
  const { result, unmount } = await setup(held(["github"]));
  await result.attach(["linear"]);
  await nuxt.toasts[0]!.actions![0]!.onClick!();
  assert.deepEqual(patches(), [{ connect: ["linear"] }, { disconnect: ["linear"] }]);
  await result.detach(["github"]);
  await nuxt.toasts[1]!.actions![0]!.onClick!();
  assert.deepEqual(patches().slice(2), [{ disconnect: ["github"] }, { connect: ["github"] }]);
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
  assert.deepEqual(result.strict.value, { asked: ["linear"], picked: ["linear", "github"] });   // the asked one, and those already called and defined
  result.cancelStrict();
  assert.equal(result.strict.value, null);
  assert.deepEqual(patches(), []);
  await unmount();
});

test("confirming sends connect and strict; the toast's Annuler sends account", async () => {
  const { result, unmount } = await setup(held(null, { strict: PLAN }));
  await result.attach(["linear"]);
  result.strict.value!.picked = ["linear"];
  assert.equal(await result.confirmStrict(), true);
  assert.deepEqual(patches(), [{ connect: ["linear"], strict: true }]);
  assert.equal(result.strict.value, null);
  await nuxt.toasts[0]!.actions![0]!.onClick!();
  assert.deepEqual(patches()[1], { account: true });
  await unmount();
});

test("a refusal is the failure, the dialog stays open and nothing is read again", async () => {
  gateway.on("PATCH /api/agents/lead", () => { throw Object.assign(new Error("refused"), { statusCode: 422, data: { why: "serveur non défini" } }); });
  let done = 0;
  const { result, unmount } = await mountComposable(() => useAgentConnect(ref("lead"), ref("Ravel"), ref(held(null, { strict: PLAN })), async () => { done++; }));
  await result.attach(["linear"]);
  assert.equal(await result.confirmStrict(), false);
  assert.ok(result.failure.value);
  assert.notEqual(result.strict.value, null);
  assert.equal(done, 0);
  assert.equal(nuxt.toasts.length, 0);
  await unmount();
});
