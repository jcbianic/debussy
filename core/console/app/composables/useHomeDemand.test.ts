import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, nuxt, settle, startEach } from "../../test/composable.ts";
import { useHomeDemand } from "./useHomeDemand.ts";

startEach(import.meta.url);

const site = { id: "site", name: "Site", steward: { id: "steward" } };
const open = async (o: { boards?: unknown[]; instance?: boolean; agents?: { id: string; label: string }[] } = {}) => {
  const refreshed: number[] = [];
  const m = await mountComposable(() => useHomeDemand({ boards: ref((o.boards ?? [site]) as never), instance: ref(o.instance ?? true), agents: ref(o.agents ?? [{ id: "ab12cd", label: "Ravel" }]), refresh: async () => { refreshed.push(1); } }));
  await settle();
  return { ...m, refreshed };
};

test("opening starts on the first choice that is on, from an empty form", async () => {
  const { result, unmount } = await open({ boards: [] });
  result.show();
  assert.equal(result.open.value, true);
  assert.equal(result.form.value.kind, "instance");
  assert.equal(result.form.value.board, "", "no board to pick");
  await unmount();
});

test("a board's steward is told in a new conversation, the new thread is marked, the threads read again", async () => {
  gateway.on("POST /api/boards/site/steward", { session: "s9", name: "n", outcome: "started", why: "" });
  const { result, refreshed, unmount } = await open();
  result.show();
  assert.equal(result.form.value.board, "site", "the first board with a steward");
  result.form.value = { ...result.form.value, text: "ajoute une colonne" };
  assert.equal(await result.submit(), true);
  assert.deepEqual(gateway.to("POST /api/boards/site/steward")[0]!.body, { text: "ajoute une colonne", new: true });
  assert.equal(result.open.value, false);
  assert.deepEqual(result.fresh.value, { session: "s9", card: 0 });
  assert.equal(refreshed.length, 1);
  assert.match(nuxt.toasts[0]!.title, /Demande envoyée/);
  await unmount();
});

test("the instance's steward is asked by a new session of the instance", async () => {
  gateway.on("POST /api/instance/sessions", { session: "s4", name: "n", outcome: "started", why: "" });
  const { result, unmount } = await open({ boards: [] });
  result.show();
  result.form.value = { ...result.form.value, text: "un premier board" };
  await result.submit();
  assert.deepEqual(gateway.to("POST /api/instance/sessions")[0]!.body, { text: "un premier board" });
  assert.deepEqual(result.fresh.value, { session: "s4", card: 0 });
  await unmount();
});

test("a learning asks the agent over the assignments chosen, and its card is the new thread", async () => {
  gateway.on("POST /api/agents/ab12cd/learn", { id: 41 });
  const { result, unmount } = await open({ boards: [] , instance: false });
  result.show();
  assert.equal(result.form.value.kind, "learn");
  result.form.value = { ...result.form.value, agent: "ab12cd", among: "last", last: 3 };
  await result.submit();
  assert.deepEqual(gateway.to("POST /api/agents/ab12cd/learn")[0]!.body, { among: "last", last: 3 });
  assert.deepEqual(result.fresh.value, { session: "", card: 41 });
  await unmount();
});

test("a refusal stays in the dialog, open, with the brick's words; nothing is marked", async () => {
  gateway.on("POST /api/agents/ab12cd/learn", () => { throw gateway.failure(409, "un apprentissage est déjà ouvert pour cet agent"); });
  const { result, refreshed, unmount } = await open({ boards: [], instance: false });
  result.show();
  result.form.value = { ...result.form.value, agent: "ab12cd" };
  assert.equal(await result.submit(), false);
  assert.equal(result.open.value, true);
  assert.match(result.failure.value, /déjà ouvert/);
  assert.equal(result.fresh.value, null);
  assert.equal(refreshed.length, 0);
  await unmount();
});

test("an incomplete form sends nothing", async () => {
  const { result, unmount } = await open();
  result.show();
  assert.equal(await result.submit(), false);
  assert.equal(gateway.to("POST /api/boards/site/steward").length, 0);
  await unmount();
});
