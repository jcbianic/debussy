import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, settle, startEach } from "../../../../test/composable.ts";
import { useCrumbNames } from "../../../../app/composables/useShell.ts";
import { useSessionHomeCrumbs } from "./useSessionHome.ts";

startEach(import.meta.url);

const HOME = { card: 39, card_title: "Fil d'Ariane", board: "self", board_name: "Self Amélioration" };
const labels = (r: { result: { value?: { label: string }[] } }) => r.result.value?.map((c) => c.label);

test("the browser asks where a session stands once its page has named it: under its card and its board, by that name", async () => {
  gateway.on("GET /api/cards/home", HOME);
  const home = await mountComposable(() => useSessionHomeCrumbs(() => "s1", false));
  assert.deepEqual([labels(home), gateway.calls.length], [undefined, 0], "a session no page has named may not exist");
  useCrumbNames().value = { s1: "orch-1" };
  await settle();
  assert.deepEqual([labels(home), gateway.to("GET /api/cards/home").map((c) => c.query)], [["Self Amélioration", "Fil d'Ariane", "orch-1"], [{ session: "s1" }]]);
  await home.unmount();
});

test("the server asks it as the page is asked, and draws it once the page has named its session: one that does not exist has no trail, nor has a page of no session", async () => {
  gateway.on("GET /api/cards/home", HOME);
  const home = await mountComposable(() => useSessionHomeCrumbs(() => "s1", true));
  assert.deepEqual([labels(home), gateway.to("GET /api/cards/home").length], [undefined, 1]);
  useCrumbNames().value = { s1: "orch-1" };
  assert.deepEqual(labels(home), ["Self Amélioration", "Fil d'Ariane", "orch-1"]);
  await home.unmount();
  gateway.on("GET /api/cards/home", () => { throw gateway.failure(404, "aucune session"); });
  const unknown = await mountComposable(() => useSessionHomeCrumbs(() => "s2", true)), elsewhere = await mountComposable(() => useSessionHomeCrumbs(() => "", true));
  assert.deepEqual([labels(unknown), labels(elsewhere), gateway.to("GET /api/cards/home").length], [undefined, undefined, 2]);
  await unknown.unmount();
  await elsewhere.unmount();
});
