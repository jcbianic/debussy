import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { InstanceSession } from "../../utils/instance.ts";
import StewardPanel from "./StewardPanel.vue";

const session = (o: Record<string, unknown> = {}) => ({
  id: "s1", name: "sujet-1", title: "Icône", status: "idle", pending: 0, started_at: "2026-11-09T11:00:00Z", ended_at: null, ...o,
}) as unknown as InstanceSession;
const props = (o: Record<string, unknown> = {}) => ({ sessions: [], busy: false, failure: "", now: Date.parse("2026-11-09T12:00:00Z"), modelValue: "", files: [], ...o });

test("without a subject, it says a subject makes the steward born, and offers a new one", async () => {
  const { find, findAll } = await mount(StewardPanel, props());
  assert.match(find("[data-test=steward-none]")!.textContent!, /naît avec le premier sujet/);
  assert.equal(findAll("[data-test=steward-subject]").length, 0);
  assert.ok(find("[data-test=steward-new]"));
});

test("each subject leads to its session; the way to the Instance page", async () => {
  const { find, findAll } = await mount(StewardPanel, props({ sessions: [session({ id: "a", name: "un" }), session({ id: "b", name: "deux", title: "", pending: 2 })] }));
  const rows = findAll("[data-test=steward-subject]");
  assert.equal(rows.length, 2);
  assert.match(rows[0]!.textContent!, /Icône/);
  assert.match(rows[1]!.textContent!, /\+2 en attente/);
  assert.equal(rows[0]!.querySelector("a")!.getAttribute("href"), "/observability/sessions/a");
  assert.equal(find("[data-test=steward-link]")!.getAttribute("href"), "/instance");
});

test("a new subject is asked to start; a click on a subject closes the panel", async () => {
  const { find, emitted } = await mount(StewardPanel, props({ sessions: [session()] }));
  (find("[data-test=steward-subject] a") as HTMLElement).click();
  assert.deepEqual(emitted.close, [[]]);
  (find("[data-test=steward-link]") as HTMLElement).click();
  assert.equal(emitted.close!.length, 2);
});
