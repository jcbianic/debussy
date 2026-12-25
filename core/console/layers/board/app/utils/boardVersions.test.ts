import { test } from "node:test";
import assert from "node:assert/strict";
import { tongueOf } from "../../../../test/i18n.ts";
import { boardVersionAuthor } from "./boardVersions.ts";

const FR = tongueOf("fr");
const owners = { card: (ref: string, name: string) => ({ icon: "i", label: `#${ref} ${name}`, to: `/cards/${ref}` }) };
const by = (author: string, author_name: string, more = {}) => ({ author, author_name, persona: null, place: "", place_name: "", ...more });
const persona = { id: "vivaldi", name: "Vivaldi", has_face: true, title: "", description: "", department: "" };

test("677:C3 an agent is drawn by its persona, with the card it works for and the link to it", () => {
  const shown = boardVersionAuthor(by("6897e4fa", "Vivaldi", { persona, place: "card:688", place_name: "Lire l'historique" }), owners, FR);
  assert.deepEqual(shown, { name: "Vivaldi", persona, card: { n: "688", title: "Lire l'historique", to: "/cards/688" } });
});

test("677:C3 a Director is « Directeur » or their own name, and the engine « Moteur », never their keys", () => {
  assert.equal(boardVersionAuthor(by("director", "director"), owners, FR).name, "Directeur");
  assert.equal(boardVersionAuthor(by("director:alice", "Alice"), owners, FR).name, "Alice");
  assert.equal(boardVersionAuthor(by("engine:sweep", "engine:sweep"), owners, FR).name, "Moteur");
});

test("677:C6 an author this machine does not know has no name to draw: « session inconnue ici », never the key", () => {
  for (const a of [by("6897e4fa", ""), by("external", "external")]) assert.deepEqual(boardVersionAuthor(a, owners, FR), { name: "session inconnue ici", unknown: true });
  assert.deepEqual(boardVersionAuthor(by("6897e4fa", "lead-3"), owners, FR), { name: "lead-3" });
});
