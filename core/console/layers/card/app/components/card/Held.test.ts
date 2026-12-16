import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Held from "./Held.vue";
import type { CardHeldDecision, CardHeldReason } from "../../utils/cards";

const reason = (kind: CardHeldReason["kind"], who: CardHeldReason["who"], extra: Partial<CardHeldReason> = {}): CardHeldReason => ({ kind, who, what: "", type: "", label: "", count: 0, line: 0, ...extra });
const held = (...reasons: CardHeldReason[]): CardHeldDecision[] => [{ id: "framing", label: "Valider le cadrage", on: [], options: [], reasons }];

test("544:C1 it offers no option and no field: the decision's name behind a lock, the pills in the fixed order, the hand of the handler", async () => {
  const { find, findAll } = await mount(Held, { held: held(reason("stale", "handler", { label: "Rapport" }), reason("missing", "handler", { label: "Mesures" })) });
  assert.equal(findAll("button, input, textarea").filter((b) => b.getAttribute("data-test") !== "card-held-toggle").length, 0);
  assert.match(find("[data-test=card-held]")!.textContent!, /Valider le cadrage/);
  assert.deepEqual(findAll("[data-test=card-held-pills] > span").map((c) => c.getAttribute("data-kind")), ["missing", "stale"]);
  assert.equal(find("[data-test=card-held-hand]")!.textContent!.replace(/\s+/g, " ").trim(), "main : handler");
  assert.equal(find("[data-test=card-held]")!.hasAttribute("data-you"), false);
});

test("544:C1 the rows are folded until the title is pressed, one per reason, each says whose turn it is", async () => {
  const { find, findAll } = await mount(Held, { held: held(reason("missing", "handler", { label: "Mesures" }), reason("question", "director", { label: "Questions" })) });
  const toggle = find("[data-test=card-held-toggle]") as HTMLButtonElement;
  assert.equal(toggle.getAttribute("aria-expanded"), "false");
  toggle.click();
  await new Promise((r) => setTimeout(r));
  assert.equal(toggle.getAttribute("aria-expanded"), "true");
  assert.deepEqual(findAll("[data-test=card-held-row]").map((r) => r.textContent!.replace(/\s+/g, " ").trim()), ["Mesures : manquantele handler dépose", "Questions : tes réponses attendentà toi de répondre"]);
});

test("544:C1 a question the Director owes tints the foot « toi » and offers « Répondre », which opens the piece that waits", async () => {
  const { find, emitted } = await mount(Held, { held: held(reason("question", "director", { label: "Questions", type: "questions" })) });
  assert.equal(find("[data-test=card-held]")!.hasAttribute("data-you"), true);
  (find("[data-test=card-held-answer]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.open?.at(-1), ["questions"]);
});
