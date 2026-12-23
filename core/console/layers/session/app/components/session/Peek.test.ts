import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { SessionView } from "../../utils/sessions.ts";
import Peek from "./Peek.vue";

const session = { id: "3a1b9c0d-0000-0000-0000-000000000000", name: "lead-7", status: "idle", pending: 0, archived: false, owner: "director", owner_name: "director", agent_name: "", for_name: "", place: "", place_name: "", requester: "director", requester_name: "director", title: "", cwd: "", role: "lead", thread: "", runs: 1, started_at: "2026-11-19T10:00:00Z", ended_at: null, cost_usd: 0, sub_sessions: 0, model: "" } as unknown as SessionView;

test("the preview does not show the session's id, and its copy button gives it whole", async () => {
  const { find, emitted } = await mount(Peek, { session, now: 0 });
  assert.doesNotMatch(find("[data-test=peek]")?.textContent ?? "", /3a1b9c0d/);
  (find("[data-test=copy-id]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.copy, [["3a1b9c0d-0000-0000-0000-000000000000"]]);
});

test("the preview says what the session is for, who asked and its agent by their names: a key only in what is copied", async () => {
  const mission = { ...session, owner: "assignment:113", owner_name: "assignment:113", agent_name: "Bach", place: "ticket:41", place_name: "Panier", role: "dny773", requester: "director:ines", requester_name: "Inès Haddad" } as SessionView;
  const owners = { ticket: (ref: string, name: string) => ({ icon: "i-x", label: `#${ref} ${name}`, to: `/tickets/${ref}` }) };
  const { find, findAll, emitted } = await mount(Peek, { session: mission, now: 0, owners });
  const fact = (label: string) => findAll("dt").find((d) => d.textContent === label)!.nextElementSibling!;
  assert.equal(fact("Pour").textContent, "#41 Panier");
  assert.equal(fact("Pour").querySelector("a")!.getAttribute("href"), "/tickets/41");
  assert.equal(fact("Demandée par").textContent, "Inès Haddad");
  assert.equal(fact("Agent").textContent, "Bach");
  assert.doesNotMatch(find("[data-test=peek]")!.textContent!, /assignment|dny773|ines|Rôle/);
  (fact("Agent").querySelector("[data-test=copy-id]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.copy, [["dny773"]]);
});
