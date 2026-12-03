// The region of what a session is doing now (ADR 0104 D3) on the fake gateway: given a session id and the signature of what its owner knows of it, it reads the
// session with the last step of its latest run when the signature changes (never on a timer) and hands the run, as the owner draws it, to its slot.
import { test } from "node:test";
import assert from "node:assert/strict";
import { h } from "vue";
import { mount } from "../../../../../test/mount.ts";
import { gateway, settle, startEach, tick } from "../../../../../test/composable.ts";
import NowRegion from "./NowRegion.vue";

startEach(import.meta.url);

const NOW = Date.parse("2026-12-03T10:02:40Z");
const detail = {
  session: { id: "s1", failure: "API Error 529" },
  runs: [{ id: 1, started_at: "2026-12-03T10:00:00Z", result: "" }],
  steps: [{ kind: "Read", text: "a" }, { kind: "Edit", text: "b" }],
};
const drawn = async (props: Record<string, unknown>) => {
  const m = await mount(NowRegion, { now: NOW, ...props }, { default: ({ run }: { run: unknown }) => h("p", { "data-test": "run" }, JSON.stringify(run)) } as never);
  await settle();
  return m;
};
const said = (find: (s: string) => Element | null) => JSON.parse(find("[data-test=run]")!.textContent!);

test("it reads the session with the last step of its run, and its slot gets the duration, the last step and the failure", async () => {
  gateway.on("GET /api/sessions/s1", detail);
  const { find } = await drawn({ session: "s1", signature: "s1:running:" });
  assert.deepEqual(gateway.to("GET /api/sessions/s1").map((c) => c.query), [{ steps: 1 }]);
  assert.deepEqual(said(find), { duration: "2 min 40 s", step: { kind: "Edit", text: "b" }, error: "API Error 529" });
});

test("a session at rest (none given) reads nothing and its slot gets no run", async () => {
  const { find } = await drawn({ session: "", signature: "" });
  assert.equal(gateway.to("GET /api/sessions/s1").length, 0);
  assert.equal(said(find), null);
});

test("it reads again when the signature changes, and on no timer", async () => {
  gateway.on("GET /api/sessions/s1", detail);
  const { set } = await drawn({ session: "s1", signature: "s1:running:" });
  await tick(120_000);
  assert.equal(gateway.to("GET /api/sessions/s1").length, 1);
  await set({ signature: "s1:failed:boom" });
  await settle();
  assert.equal(gateway.to("GET /api/sessions/s1").length, 2);
});
