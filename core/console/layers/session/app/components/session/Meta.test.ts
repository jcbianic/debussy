import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { SessionView } from "../../utils/sessions.ts";
import Meta from "./Meta.vue";

const session = { id: "3a1b9c0d-0000-0000-0000-000000000000", owner: "assignment:1", owner_name: "lead-7", requester: "director", requester_name: "director", role: "lead", thread: "t" } as SessionView;

test("a session of an agent says who speaks in it, by its persona, where it said its role", async () => {
  const { find } = await mount(Meta, { session, persona: { id: "lead", name: "Ravel", has_face: true } });
  const text = find("[data-test=meta]")?.textContent ?? "";
  assert.match(text, /Ravel/);
  assert.doesNotMatch(text, /rôle lead/);
});

test("the role of the agent is beside its name, and absent when it has none", async () => {
  const { find } = await mount(Meta, { session, persona: { id: "lead", name: "Ravel", has_face: true, title: "Product Owner", description: "Tient le cap." } });
  assert.equal(find("[data-test=role]")!.textContent, "Product Owner");
  const bare = await mount(Meta, { session, persona: { id: "lead", name: "Ravel", has_face: true, title: "", description: "" } });
  assert.equal(bare.find("[data-test=role]"), null);
});

test("its id is not in the text, and the copy button gives it whole", async () => {
  const { find, emitted } = await mount(Meta, { session });
  assert.doesNotMatch(find("[data-test=meta]")?.textContent ?? "", /3a1b9c0d/);
  (find("[data-test=copy-id]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.copy, [["3a1b9c0d-0000-0000-0000-000000000000"]]);
});

test("without a persona it says no role: an agent's id is not read", async () => {
  const { find } = await mount(Meta, { session });
  assert.doesNotMatch(find("[data-test=meta]")?.textContent ?? "", /lead(?!-)/);
});

test("it says which harness the session runs on, by its name for a person", async () => {
  const vibe = await mount(Meta, { session: { ...session, harness: "vibe" } as SessionView });
  assert.match(vibe.find("[data-test=meta]")?.textContent ?? "", /Mistral Vibe/);
  const claude = await mount(Meta, { session: { ...session, harness: "claude" } as SessionView });
  assert.match(claude.find("[data-test=meta]")?.textContent ?? "", /Claude Code/);
});
