import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { SessionView } from "../../utils/sessions.ts";
import Peek from "./Peek.vue";

const session = { id: "3a1b9c0d-0000-0000-0000-000000000000", name: "lead-7", status: "idle", pending: 0, archived: false, owner_name: "director", requester_name: "director", title: "", cwd: "", role: "lead", thread: "", runs: 1, started_at: "2026-11-19T10:00:00Z", ended_at: null, cost_usd: 0, sub_sessions: 0, model: "" } as unknown as SessionView;

test("the preview does not show the session's id, and its copy button gives it whole", async () => {
  const { find, emitted } = await mount(Peek, { session, now: 0 });
  assert.doesNotMatch(find("[data-test=peek]")?.textContent ?? "", /3a1b9c0d/);
  (find("[data-test=copy-id]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.copy, [["3a1b9c0d-0000-0000-0000-000000000000"]]);
});
