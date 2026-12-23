import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, tick, startEach } from "../../../../test/composable.ts";
import { useState } from "../../../../test/nuxt.ts";
import { LEDGER } from "../../../../app/utils/polling.ts";
import { useInstanceDraft } from "./useInstanceDraft.ts";

startEach(import.meta.url);

const waiting = (o: Record<string, unknown> = {}) => ({ armed: true, subjects: [], count: 0, asked: false, outcome: null, ...o });
const open = (id = "i1") => mountComposable(() => useInstanceDraft(() => id));
const alerted = () => waiting({ outcome: { state: "published", at: new Date(Date.now() - 20000).toISOString(), url: "", title: "", why: "", invalid: ["boards/x.toml"], blockers: [], restart: [], following: "" } });

test("331:C11 a draft with one write waiting is read, and its publication asked by a click", async () => {
  gateway.on("GET /api/instance/draft", waiting({ subjects: ["agent skill update kjm604"], count: 1 }));
  const { result, unmount } = await open();
  assert.equal(result.draft.value?.count, 1);

  gateway.on("POST /api/instance/draft/publish", waiting({ subjects: ["agent skill update kjm604"], count: 1, asked: true }));
  assert.equal(await result.publish(), true);
  assert.equal(result.draft.value?.asked, true, "what the ask answers is shown at once, before the next read");
  await unmount();
});

test("331:C11 the draft is read again and again, the moment the engine takes the ask included", async () => {
  gateway.on("GET /api/instance/draft", waiting({ subjects: ["x"], count: 1, asked: true }));
  const { result, unmount } = await open();
  gateway.on("GET /api/instance/draft", waiting({ subjects: ["x"], count: 1, outcome: { state: "publishing" } }));
  await tick(2000);
  assert.equal(result.draft.value?.outcome?.state, "publishing");
  await unmount();
});

test("with the stream open, the draft is read again when the gateway's mark moves (its worktree is in it), not every 2 s", async () => {
  gateway.on("GET /api/instance/draft", waiting());
  const { result, unmount } = await open();
  try {
    LEDGER.said("g:1");
    await tick(10_000);
    const read = gateway.to("GET /api/instance/draft").length;
    await tick(10000);
    assert.equal(gateway.to("GET /api/instance/draft").length, read, "nothing moved: no git log on a timer");
    gateway.on("GET /api/instance/draft", waiting({ subjects: ["board edit x"], count: 1 }));
    LEDGER.said("g:2");   // a gesture committed in the draft: its branch moved the mark
    await tick(2000);
    assert.equal(result.draft.value?.count, 1);
  } finally {
    LEDGER.lost();
    await unmount();
  }
});

test("331:C11 a refused ask says why and keeps what was read", async () => {
  gateway.on("GET /api/instance/draft", waiting({ subjects: ["x"], count: 1 }));
  gateway.on("POST /api/instance/draft/publish", () => { throw gateway.failure(409, "rien à publier", "NOTHING_TO_PUBLISH"); });
  const { result, unmount } = await open();
  assert.equal(await result.publish(), false);
  assert.ok(result.failure.value);
  assert.equal(result.draft.value?.count, 1);
  await unmount();
});

test("414:C7 the window closed on a publication with an alert keeps it seen, for this instance, after a reload", async () => {
  const w = alerted();
  gateway.on("GET /api/instance/draft", w);
  const first = await open();
  assert.equal(first.result.state.value, "published", "stays past 8 s");
  first.result.open.value = true;
  await tick(10);
  first.result.open.value = false;
  await tick(10);
  assert.equal(first.result.state.value, null);
  await first.unmount();
  const again = await open();
  assert.equal(again.result.state.value, null, "after a reload");
  await again.unmount();
  const other = await open("i2");
  assert.equal(other.result.state.value, "published", "another instance has seen nothing");
  await other.unmount();
});

test("414:C7 closing the window on what waits sees nothing", async () => {
  gateway.on("GET /api/instance/draft", waiting({ subjects: ["x"], count: 1 }));
  const { result, unmount } = await open();
  result.open.value = true;
  await tick(10);
  result.open.value = false;
  await tick(10);
  assert.deepEqual(useState("cookie:debussy-draft-seen", () => ({})).value, {});
  await unmount();
});

test("the window shuts when the pill has nothing left to say", async () => {
  gateway.on("GET /api/instance/draft", waiting({ subjects: ["x"], count: 1 }));
  const { result, unmount } = await open();
  result.open.value = true;
  gateway.on("GET /api/instance/draft", waiting());
  await tick(10_000);
  assert.equal(result.state.value, null);
  assert.equal(result.open.value, false);
  await unmount();
});

test("414:C10 the palette's command is there only when a gesture waits, and opens the window without publishing", async () => {
  const at = new Date(Date.now() - 20000).toISOString();
  const out = (state: string) => ({ state, at, url: "", title: "", why: "", invalid: [], blockers: [], restart: [], following: "" });
  const draft: Record<string, Record<string, unknown> | null> = {
    pending: waiting({ subjects: ["x"], count: 1 }),
    failed: waiting({ subjects: ["x"], count: 1, outcome: out("failed") }),
    conflict: waiting({ subjects: ["x"], count: 1, outcome: out("conflict") }),
    asked: waiting({ subjects: ["x"], count: 1, asked: true }),
    publishing: waiting({ subjects: ["x"], count: 1, outcome: out("publishing") }),
    published: alerted(),
    none: waiting(),
  };
  let published = 0;
  gateway.on("POST /api/instance/draft/publish", () => { published++; return waiting(); });
  for (const [name, w] of Object.entries(draft)) {
    gateway.on("GET /api/instance/draft", w);
    const { result, unmount } = await open();
    const command = result.command.value;
    if (name === "pending" || name === "failed") {
      assert.ok(command, name);
      command!();
      assert.equal(result.open.value, true, name);
    } else assert.equal(command, undefined, name);
    await unmount();
  }
  assert.equal(published, 0);
});

test("567:C1 a NO_TAKER ask says it in the console's words, and the state is read again", async () => {
  gateway.on("GET /api/instance/draft", waiting({ subjects: ["x"], count: 1 }));
  gateway.on("POST /api/instance/draft/publish", () => { throw gateway.failure(409, "no taker", "NO_TAKER"); });
  const { result, unmount } = await open();
  assert.equal(await result.publish(), false);
  assert.match(result.failure.value, /^Publication refusée : rien ne prend les demandes\./);
  assert.match(result.failure.value, /Le brouillon est gardé\.$/);
  await unmount();
});
