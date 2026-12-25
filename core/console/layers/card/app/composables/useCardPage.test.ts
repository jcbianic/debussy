import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, nuxt, settle, startEach } from "../../../../test/composable.ts";
import { COURSE_TAKEN, FRAMING, QUESTIONS, detail } from "../../test/fixtures.ts";
import { useCardPage } from "./useCardPage.ts";

startEach(import.meta.url);

test("a card reads its journal and its digest, the slowest reads of the page, on their tab alone", async () => {
  gateway.on("GET /api/cards/1", detail({ groups: [] }));
  gateway.on("GET /api/journal", { lines: [], next: null });
  gateway.on("GET /api/journal/digest", { scope: "card:1" });
  const asked = () => ["GET /api/journal", "GET /api/journal/digest"].map((r) => gateway.to(r).length);
  nuxt.route.query = { vue: "echange" };
  const { unmount } = await mountComposable(() => useCardPage(ref("1")));
  await settle();
  assert.deepEqual(asked(), [0, 0]);
  nuxt.route.query = { vue: "journal" };
  await settle();
  assert.deepEqual(asked(), [1, 1]);
  await unmount();
});

// Card 675: a framing verdict awaited, the prototype under it in the role `answer`.
const PROTO = { ...FRAMING, type: "prototype", label: "Le prototype", form: "prototype", count: 1, versions: [{ ...FRAMING.versions[1]!, decision: null, deposits: [{ ...FRAMING.versions[1]!.deposits[0]!, id: 11, type: "prototype" }] }] };
const framingCard = (types: unknown[]) => detail({
  course: detail().course.map((g) => (g.stage === "framing" ? { ...g, decisions: [{ ...COURSE_TAKEN, status: "awaited", green: false, pieces: [...COURSE_TAKEN.pieces, { type: "prototype", role: "answer" }] }] } : g)) as never,
  groups: [{ label: "", types }] as never, awaited: [],
});

test("675:C7 a prototype arriving does not move the tab open; the next visit opens on it", async () => {
  gateway.on("GET /api/cards/1", framingCard([FRAMING, QUESTIONS]));
  nuxt.route.query = {};
  const first = await mountComposable(() => useCardPage(ref("1")));
  await settle();
  assert.equal(first.result.tab.value, "questions");
  gateway.on("GET /api/cards/1", framingCard([FRAMING, QUESTIONS, PROTO]));
  await first.result.refresh();
  await settle();
  assert.equal(first.result.data.value!.groups[0]!.types.length, 3, "read again");
  assert.equal(first.result.tab.value, "questions");
  await first.unmount();
  const next = await mountComposable(() => useCardPage(ref("1")));
  await settle();
  assert.equal(next.result.tab.value, "prototype");
  await next.unmount();
});

test("675:C8 an address that names a tab opens it", async () => {
  gateway.on("GET /api/cards/1", framingCard([FRAMING, PROTO]));
  nuxt.route.query = { vue: "framing" };
  const { result, unmount } = await mountComposable(() => useCardPage(ref("1")));
  await settle();
  assert.equal(result.tab.value, "framing");
  await unmount();
});
