import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Stale from "./Stale.vue";
import type { CardRefusal } from "../../utils/cards";

const STALE = {
  line: { id: 41, at: "2026-11-28T10:42:00Z", actor: "director:alice", actor_name: "alice", kind: "decision", text: "Verdict : Vert", card: 1, card_title: "T", state: "", state_label: "", artifact: "", label: "", decision: "validation", option: "ok", green: true, note: "", to: 0, files: [], tone: "green", role: "judges", weight: "major", owner: "card:1" },
  from: 39,
  to: 42,
} as unknown as CardRefusal;

test("it says who passed what, and when in the reader's zone, since his reading; nothing was sent, his note is kept, and the places it moved from and to", async () => {
  const { find } = await mount(Stale, { stale: STALE });
  const text = find("[data-test=card-stale]")!.textContent!.replace(/\s+/g, " ");
  assert.match(find("[data-test=card-stale-line]")!.textContent!, /alice.*Verdict : Vert/);
  assert.match(find("[data-test=card-stale-line]")!.textContent!, /à .*\d{2}:\d{2} depuis votre lecture/);
  assert.match(text, /rien envoyé/);
  assert.match(text, /note gardée/);
  assert.equal(find("[data-test=card-stale-seen]")!.textContent!.replace(/\s+/g, ""), "#39→#42");
  assert.equal(find("[data-test=card-stale]")!.getAttribute("role"), "status");
});

test("a green decision of a peer carries no note; a note of the line is quoted", async () => {
  const { find } = await mount(Stale, { stale: { ...STALE, line: { ...STALE.line, note: "À revoir." } } });
  assert.equal(find("[data-test=card-stale-note]")!.textContent!.trim(), "À revoir.");
});

test("it can be closed", async () => {
  const { find, emitted } = await mount(Stale, { stale: STALE });
  (find("[data-test=card-stale-close]") as HTMLButtonElement).click();
  assert.equal(emitted.close?.length, 1);
});
