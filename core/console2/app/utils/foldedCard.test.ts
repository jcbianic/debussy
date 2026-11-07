import { test } from "node:test";
import assert from "node:assert/strict";
import { foldedCardParts } from "./foldedCard.ts";

test("la ligne repliée porte le nom, l'identifiant ouvre le détail", () => {
  const { summary, detail } = foldedCardParts({ task: "t3", title: "Un nom lisible" });
  assert.equal(summary.label, "Un nom lisible");
  assert.ok(!summary.label.includes("t3"));
  assert.equal(detail.id, "t3");
  assert.equal(detail.title, "Un nom lisible");
});

test("sans nom, la ligne se rabat sur l'identifiant", () => {
  assert.equal(foldedCardParts({ task: "t3", title: "" }).summary.label, "t3");
  assert.equal(foldedCardParts({ task: "t3" }).summary.label, "t3");
  assert.equal(foldedCardParts({ task: "t3", title: "  " }).summary.label, "t3");
});
