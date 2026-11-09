import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { SessionView } from "../../utils/sessions.ts";
import Actions from "./Actions.vue";

const session = (more: Partial<SessionView> = {}) => ({ status: "running", archived: false, ...more }) as SessionView;
const props = (more = {}) => ({ session: session(), busy: false, failure: "", ...more });

test("the refusal of an act of the rail is shown with the acts, and only when there is one", async () => {
  const { find, set } = await mount(Actions, props());
  assert.equal(find("[data-test=session-act-failure]"), null);
  await set({ failure: "La session n'est pas en cours." });
  assert.match(find("[data-test=session-act-failure]")!.textContent ?? "", /pas en cours/);
});
