// What the card layer's utils and catalogue say for a card's artifacts, in the reader's language: French is the reference (cards.test.ts),
// English is here. Each plural is tried at 0, 1 and 2, in both.
import { test } from "node:test";
import assert from "node:assert/strict";
import { tongueOf } from "../../../../test/i18n.ts";
import { cardArtifactCrumbs, cardAuthorMessage, cardConfigText } from "./cards.ts";

const fr = tongueOf("fr");
const en = tongueOf("en");

test("an artifact's trail, its author's message and a capture's config are said in English, and in French", () => {
  const card = { id: 7, title: "Le tri", board: "" };
  assert.deepEqual(cardArtifactCrumbs(card, "", "framing", "Framing", 2, en).map((c) => c.label), ["Observability", "Cards", "Le tri", "Framing", "version 2"]);
  assert.deepEqual(cardArtifactCrumbs(card, "", "framing", "Cadrage", 2, fr).map((c) => c.label), ["Observabilité", "Cartes", "Le tri", "Cadrage", "version 2"]);
  assert.deepEqual(cardArtifactCrumbs({ ...card, board: "self" }, "Self", "framing", "Framing", 2, en).map((c) => c.label), ["Self", "Le tri", "Framing", "version 2"]);
  assert.equal(cardAuthorMessage({ id: 77 }, "framing", 2, "framing.md", en), "About your artifact “framing.md” (framing, version 2, card 77): ");
  assert.equal(cardAuthorMessage({ id: 77 }, "framing", 2, "cadrage.md", fr), "À propos de ton artefact « cadrage.md » (framing, version 2, carte 77) : ");
  assert.equal(cardConfigText("", en), "no axis");
  assert.equal(cardConfigText("", fr), "sans axe");
  assert.equal(cardConfigText("device=mobile,theme=dark", en), "mobile · dark");
});

test("the artifacts' counts agree at 0, 1 and 2, in French and in English", () => {
  // eslint-disable-next-line @intlify/vue-i18n/no-dynamic-keys -- each plural of the list, at 0, 1 and 2
  const said = (tongue: typeof en, key: string, params: Record<string, unknown>) => [0, 1, 2].map((n) => tongue.t(key as never, { n, ...params }));
  assert.deepEqual(said(en, "card.questions.open", {}), ["0 open questions", "1 open question", "2 open questions"]);
  assert.deepEqual(said(fr, "card.questions.open", {}), ["0 question ouverte", "1 question ouverte", "2 questions ouvertes"]);
  assert.deepEqual(said(en, "card.versions.links", {}), ["0 links", "1 link", "2 links"]);
  assert.deepEqual(said(fr, "card.versions.links", {}), ["0 lien", "1 lien", "2 liens"]);
  assert.deepEqual(said(en, "card.captures.feedback", {}), ["0 pending comments", "1 pending comment", "2 pending comments"]);
  assert.deepEqual(said(fr, "card.captures.feedback", {}), ["0 commentaire en attente", "1 commentaire en attente", "2 commentaires en attente"]);
  assert.deepEqual(said(en, "card.steps.done", { label: "Done" }), ["Done · 0 answers", "Done · 1 answer", "Done · 2 answers"]);
  assert.deepEqual(said(fr, "card.steps.done", { label: "Fini" }), ["Fini · 0 réponse", "Fini · 1 réponse", "Fini · 2 réponses"]);
});
