import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, nuxt, startEach } from "../../../../test/composable.ts";
import { useBoardRoutines } from "./useBoardRoutines.ts";

startEach(import.meta.url);

const routine = { routine: { id: "hygiene", label: "Hygiène", every: 30, title: "T", type: "", brief: "", quota: "", places: 0, empty: false }, on: true, card: 0, last_at: "", next_at: "", held: "", why: "" };
const detail = (routines: unknown[]) => ref({ board: { id: "b1", routines } });

test("the routines are read only when the board declares some", async () => {
  gateway.on("GET /api/boards/b1/routines", { board: "b1", routines: [routine] });
  const some = await mountComposable(() => useBoardRoutines(ref("b1"), detail([routine.routine]) as never));
  await some.result.ready;
  assert.deepEqual(some.result.routines.value.map((r) => r.routine.id), ["hygiene"]);
  await some.unmount();
  gateway.on("GET /api/boards/b2/routines", { board: "b2", routines: [routine] });
  const none = await mountComposable(() => useBoardRoutines(ref("b2"), detail([]) as never));
  await none.result.ready;
  assert.deepEqual(none.result.routines.value, []);
  assert.equal(gateway.to("GET /api/boards/b2/routines").length, 0);
  await none.unmount();
});

test("the board's cards page and its configuration page read under one key", async () => {
  gateway.on("GET /api/boards/b1/routines", { board: "b1", routines: [routine] });
  const { result, unmount } = await mountComposable(() => useBoardRoutines(ref("b1"), detail([routine.routine]) as never));
  await result.ready;
  assert.deepEqual([...nuxt.data.keys()].filter((k) => k.startsWith("board-routines")), ["board-routines-b1"]);
  await unmount();
});
