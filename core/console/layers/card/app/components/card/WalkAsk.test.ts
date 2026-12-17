import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { startEach } from "../../../../../test/composable.ts";
import WalkAsk from "./WalkAsk.vue";

startEach(import.meta.url);

const agents = [{ id: "dev", name: "Fauré", title: "Développeur" }, { id: "arch", name: "Farrenc", title: "Architecte" }];
const props = (more = {}) => ({ open: true, card: "42", agents, agent: "arch", kept: false, session: "", prefill: "", send: async () => {}, ...more });

test("548:C2 the head names each agent with its role, and says whether the choice is kept", async () => {
  const m = await mount(WalkAsk, props());
  const options = [...document.querySelectorAll("[data-test=walk-ask-agent] option")].map((o) => o.textContent);
  assert.deepEqual(options, ["Fauré · Développeur", "Farrenc · Architecte"]);
  assert.match(document.querySelector("[data-test=walk-ask-kept]")!.textContent!, /Par défaut/);
  m.unmount();
  const kept = await mount(WalkAsk, props({ kept: true }));
  assert.match(document.querySelector("[data-test=walk-ask-kept]")!.textContent!, /retenu/);
  kept.unmount();
});
