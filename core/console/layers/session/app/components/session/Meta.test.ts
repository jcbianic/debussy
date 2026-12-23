import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { SessionView } from "../../utils/sessions.ts";
import Meta from "./Meta.vue";

const session = { id: "3a1b9c0d-0000-0000-0000-000000000000", owner: "ticket:1", owner_name: "Le ticket", agent_name: "", for_name: "", place: "", place_name: "", requester: "director", requester_name: "director", role: "lead", thread: "t" } as SessionView;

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

const mission = { ...session, owner: "assignment:113", owner_name: "assignment:113", agent_name: "Bach", place: "ticket:41", place_name: "Panier", requester: "director:ines", requester_name: "Inès Haddad", thread: "" } as SessionView;
const owners = { ticket: (ref: string, name: string) => ({ icon: "i-x", label: `#${ref} ${name}`, to: `/tickets/${ref}` }) };

test("a mission's session says whose mission it is and on what, a link, and who asked by their name, never a key nor a login", async () => {
  const { find } = await mount(Meta, { session: mission, owners, persona: { id: "dny773", name: "Bach", has_face: true, title: "", description: "" } });
  assert.equal(find("[data-test=owner]")!.textContent, "Mission de Bach sur #41 Panier");
  assert.equal(find("[data-test=owner] a")!.getAttribute("href"), "/tickets/41");
  const text = find("[data-test=meta]")!.textContent!;
  assert.match(text, /demandée par Inès Haddad/);
  assert.doesNotMatch(text, /assignment|ines|dny773|fil/);
  assert.equal(text.match(/Bach/g)!.length, 1);
});

test("a mission for the Director names no ticket, a delegation says for whom, and an anonymous Director is « Directeur »", async () => {
  const own = await mount(Meta, { session: { ...mission, place: "director", place_name: "", for_name: "Vivaldi", requester: "director", requester_name: "director" } as SessionView, owners });
  assert.equal(own.find("[data-test=owner]")!.textContent, "Mission de Bach");
  assert.match(own.find("[data-test=meta]")!.textContent!, /pour Vivaldi.*demandée par Directeur/);
});
