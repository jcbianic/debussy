import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { InstanceSession } from "../../utils/instance.ts";
import StewardPill from "./StewardPill.vue";

const session = (o: Record<string, unknown> = {}) => ({
  id: "s1", name: "sujet-1", title: "", status: "idle", pending: 0, started_at: "2026-11-09T11:00:00Z", ended_at: null, ...o,
}) as unknown as InstanceSession;
const persona = { id: "claire", name: "Claire", function: "instance-steward", has_face: true };
const props = (o: Record<string, unknown> = {}) => ({ sessions: [], persona: null, agent: null, busy: false, failure: "", clock: () => Date.parse("2026-11-09T12:00:00Z"), modelValue: "", files: [], ...o });
const text = (el: Element | null) => el!.textContent!.replace(/\s+/g, " ").trim();

test("before any subject: the agent of the post, its role, a conversation's icon and no face (UX 99)", async () => {
  const { find } = await mount(StewardPill, props({ agent: { ...persona, name: "Satie", title: "Instance Steward" } }));
  assert.equal(text(find("[data-test=steward-name]")), "Satie · Instance Steward");
  assert.equal(find("[data-test=steward-text]"), null);
  assert.equal(find(".persona__face"), null);
  assert.equal(find(".instance-steward__icon")!.getAttribute("data-icon"), "i-lucide-message-circle");
  const pill = find("[data-test=steward-pill]")!;
  assert.equal(pill.getAttribute("aria-label"), "Satie (Instance Steward) : pas encore de conversation");
  assert.equal(pill.getAttribute("title"), pill.getAttribute("aria-label"));
});

test("once born: the persona on duty, its face, and what is at work", async () => {
  const sessions = [session({ id: "a", status: "running", pending: 1 }), session({ id: "b", status: "starting", pending: 2 }), session({ id: "c" })];
  const { find } = await mount(StewardPill, props({ sessions, persona }));
  assert.equal(text(find("[data-test=steward-name]")), "Claire · Instance Steward");
  assert.equal(find("img.persona__face--s")!.getAttribute("src"), "/api/agents/claire/face");
  assert.equal(text(find("[data-test=steward-text]")), "2 en cours · 3 en attente");
});

test("born, without a face or a persona read yet: an initial, and it rests when nothing runs", async () => {
  const { find, set } = await mount(StewardPill, props({ sessions: [session()], persona: { ...persona, has_face: false } }));
  assert.equal(text(find(".persona__initial.persona__face--s")), "C");
  assert.equal(text(find("[data-test=steward-text]")), "au repos");
  await set({ persona: null });
  assert.equal(text(find("[data-test=steward-name]")), "Instance Steward");
  assert.equal(find("img.persona__logo")!.getAttribute("src"), "/providers/claude.svg");
});
