import { test } from "node:test";
import assert from "node:assert/strict";
import { ref, shallowRef } from "vue";
import { gateway, mountComposable, nuxt, settle, startEach } from "../../../../test/composable.ts";
import type { AgentAssignments } from "../utils/assignments.ts";
import { useAgentDelegations } from "./useAgentDelegations.ts";

startEach(import.meta.url);

const rows = (from: number, n: number) => Array.from({ length: n }, (_, i) => ({ id: from - i, name: `d-${from - i}` }));
const totals: Record<string, number> = { given: 120, received: 3 };
const answer = (req: { query?: Record<string, string> }) => {
  const all = totals[req.query?.among ?? "given"]!;
  const offset = Number(req.query?.offset ?? 0);
  const limit = Number(req.query?.limit ?? 50);
  return { assignments: rows(all - offset, Math.max(0, Math.min(limit, all - offset))), total: all } as unknown as AgentAssignments;
};
const route = "GET /api/agents/lead/assignments";
const queries = () => gateway.to(route).map((r) => r.query);

test("each list reads the page its own address params say, once the tab is shown; hidden, nothing is read", async () => {
  nuxt.route.query = { given_page: "2", received_size: "25" };
  totals.given = 120;
  gateway.on(route, answer as never);
  const shown = ref(false);
  const { result, unmount } = await mountComposable(() => useAgentDelegations(ref("lead"), shown));
  await settle();
  assert.equal(gateway.to(route).length, 0);
  shown.value = true;
  await settle();
  const asked = queries();
  assert.equal(asked.length, 2);
  assert.deepEqual(asked.find((q) => q?.among === "given"), { among: "given", limit: 50, offset: 50 });
  assert.deepEqual(asked.find((q) => q?.among === "received"), { among: "received", limit: 25, offset: 0 });
  assert.equal(result.given.data.value?.total, 120);
  assert.equal(result.received.data.value?.total, 3);
  await unmount();
});

test("changing one list does not read the other; coming back to the tab reads nothing", async () => {
  nuxt.route.query = {};
  totals.given = 120;
  gateway.on(route, answer as never);
  const shown = ref(true);
  const { result, unmount } = await mountComposable(() => useAgentDelegations(ref("lead"), shown));
  await settle();
  assert.equal(gateway.to(route).length, 2);
  await result.received.resize(25);
  await settle();
  assert.equal(gateway.to(route).length, 3);
  assert.deepEqual(queries().at(-1), { among: "received", limit: 25, offset: 0 });
  await result.given.show(2);
  await settle();
  assert.equal(gateway.to(route).length, 4);
  assert.deepEqual(queries().at(-1), { among: "given", limit: 50, offset: 50 });
  shown.value = false;
  await settle();
  shown.value = true;
  await settle();
  assert.equal(gateway.to(route).length, 4);
  await unmount();
});

test("a page beyond the last is brought back to it, list by list, the other's keys untouched", async () => {
  nuxt.route.query = { given_page: "9", given_size: "25", received_page: "1", received_size: "10" };
  totals.given = 60;
  gateway.on(route, answer as never);
  const { unmount } = await mountComposable(() => useAgentDelegations(ref("lead"), ref(true)));
  await settle();
  assert.equal(nuxt.route.query.given_page, "3");
  assert.equal(nuxt.route.query.received_size, "10");
  assert.deepEqual(queries().filter((q) => q?.among === "given").at(-1), { among: "given", limit: 25, offset: 50 });
  await unmount();
});

test("an unreadable list says so, and reload reads both again when shown, else when next shown", async () => {
  nuxt.route.query = {};
  totals.given = 2;
  let down = true;
  gateway.on(route, ((req: { query?: Record<string, string> }) => { if (down) throw new Error("down"); return answer(req); }) as never);
  const shown = ref(true);
  const { result, unmount } = await mountComposable(() => useAgentDelegations(ref("lead"), shown));
  await settle();
  assert.ok(result.given.error.value);
  assert.ok(result.received.error.value);
  down = false;
  await result.reload();
  assert.equal(result.given.data.value?.total, 2);
  assert.equal(result.received.data.value?.total, 3);
  const before = gateway.to(route).length;
  shown.value = false;
  await settle();
  await result.reload();
  assert.equal(gateway.to(route).length, before);
  shown.value = true;
  await settle();
  assert.equal(gateway.to(route).length, before + 2);
  await unmount();
});

const summaryRoute = "GET /api/agents/lead/delegations";
const summary = { given: 120, received: 3, partners: [{ agent: "ab12cd", agent_name: "Farrenc", given: 120, received: 3 }] };

test("the summary is read once when the tab is first shown, never on a tick, and again on reload", async () => {
  nuxt.route.query = {};
  totals.given = 120;
  gateway.on(route, answer as never);
  gateway.on(summaryRoute, (() => summary) as never);
  const shown = ref(false);
  const { result, unmount } = await mountComposable(() => useAgentDelegations(ref("lead"), shown));
  await settle();
  assert.equal(gateway.to(summaryRoute).length, 0);
  shown.value = true;
  await settle();
  assert.equal(gateway.to(summaryRoute).length, 1);
  assert.equal(result.summary.data.value?.partners[0]?.agent_name, "Farrenc");
  shown.value = false;
  await settle();
  shown.value = true;
  await settle();
  assert.equal(gateway.to(summaryRoute).length, 1);
  await result.reload();
  assert.equal(gateway.to(summaryRoute).length, 2);
  await unmount();
});

test("the summary the server drew is asked of the gateway when it is read again, as the lists are: the page may be the browser's own copy of it, older than they are", async () => {
  nuxt.route.query = {};
  gateway.on(route, answer as never);
  gateway.on(summaryRoute, (() => ({ ...summary, given: 121 })) as never);
  nuxt.data.set("agent-delegations-summary-lead", { data: shallowRef(summary), error: shallowRef(undefined) });
  nuxt.hydrating = true;
  const shown = ref(true);
  const { result, unmount } = await mountComposable(() => useAgentDelegations(ref("lead"), shown));
  const seen = () => [gateway.to(summaryRoute).length, result.summary.data.value?.given];
  assert.deepEqual(seen(), [0, 120], "drawn by the server");
  const readAgain = async () => { shown.value = false; await settle(); shown.value = true; await settle(); };
  await readAgain();
  assert.deepEqual(seen(), [1, 121]);
  await readAgain();
  assert.deepEqual(seen(), [1, 121], "its own answer is held");
  await unmount();
});

test("the tab left before what it asked is answered, then shown again: the answer is drawn, never what was drawn before it", async () => {
  nuxt.route.query = {};
  const answers: (() => void)[] = [], late = (given: unknown) => () => new Promise((ok) => { answers.push(() => ok(given)); });
  gateway.on(route, late({ assignments: [], total: 121 }) as never);
  gateway.on(summaryRoute, late({ ...summary, given: 121 }) as never);
  for (const [key, drawn] of [["summary", summary], ["given", { assignments: [], total: 120 }], ["received", { assignments: [], total: 120 }]]) nuxt.data.set(`agent-delegations-${key}-lead`, { data: shallowRef(drawn), error: shallowRef(undefined) });
  nuxt.hydrating = true;   // onto what the server drew, which may be the browser's own copy: it is asked again (`readRedrawn`)
  const shown = ref(false);
  const { result, unmount } = await mountComposable(() => useAgentDelegations(ref("lead"), shown));
  for (const now of [true, false, true]) { shown.value = now; await settle(); }
  assert.equal(answers.length, 3, "each is asked once");
  for (const give of answers) give();
  await settle();
  assert.deepEqual([result.summary.data.value?.given, result.given.data.value?.total, result.received.data.value?.total], [121, 121, 121]);
  await unmount();
});

test("avec and sens in the address reach both lists; picking resets both pages to 1, picking it again lets it go", async () => {
  nuxt.route.query = { avec: "ab12cd", sens: "given", given_page: "2", received_page: "1" };
  totals.given = 120;
  gateway.on(route, answer as never);
  gateway.on(summaryRoute, (() => summary) as never);
  const { result, unmount } = await mountComposable(() => useAgentDelegations(ref("lead"), ref(true)));
  await settle();
  assert.deepEqual(queries().find((q) => q?.among === "given"), { among: "given", limit: 50, offset: 50, partner: "ab12cd" });
  assert.equal(queries().find((q) => q?.among === "received")?.partner, "ab12cd");
  assert.equal(result.side.value, "given");
  await result.pick("ab12cd", "received");
  await settle();
  assert.equal(nuxt.route.query.sens, "received");
  assert.equal(nuxt.route.query.given_page, undefined);
  assert.deepEqual(queries().filter((q) => q?.among === "given").at(-1), { among: "given", limit: 50, offset: 0, partner: "ab12cd" });
  await result.pick("ab12cd", "received");
  await settle();
  assert.equal(nuxt.route.query.avec, undefined);
  assert.equal(nuxt.route.query.sens, undefined);
  await unmount();
});

test("a partner the summary does not know is taken out of the address", async () => {
  nuxt.route.query = { avec: "zzzzzz", sens: "received" };
  gateway.on(route, answer as never);
  gateway.on(summaryRoute, (() => summary) as never);
  const { unmount } = await mountComposable(() => useAgentDelegations(ref("lead"), ref(true)));
  await settle();
  assert.equal(nuxt.route.query.avec, undefined);
  assert.equal(nuxt.route.query.sens, undefined);
  await unmount();
});
