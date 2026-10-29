import { test } from "node:test";
import assert from "node:assert/strict";
import { parseCommand } from "../../contract/contract.ts";
import { buildPostmortem, draftOf, emptyDraft, LIMITS } from "./postmortem.ts";

const ok = { ...emptyDraft(), outcome: "partiel" as const, observed: "  Constaté  " };

test("la commande est celle que le cœur accepte : texte rogné, listes vides et suites sans titre écartées", () => {
  const r = buildPostmortem("p-1", { ...ok, wentWell: [" a ", ""], toImprove: [], followups: [{ title: " Suite ", kind: "carte" }, { title: "  ", kind: "issue" }] });
  assert.ok(r.ok);
  assert.deepEqual(r.command, { kind: "postmortem", task: "p-1", outcome: "partiel", observed: "Constaté", wentWell: ["a"], followups: [{ title: "Suite", kind: "carte" }] });
  assert.deepEqual(parseCommand(JSON.parse(JSON.stringify(r.command))), r.command);
});

test("l'issue et « ce qu'on constate » sont obligatoires, les bornes du cœur sont dites avant l'envoi", () => {
  assert.deepEqual(buildPostmortem("t", { ...ok, outcome: "" }), { ok: false, field: "outcome", message: "Choisis l'issue : atteint, partiel ou manqué" });
  const noObserved = buildPostmortem("t", { ...ok, observed: "   " });
  assert.ok(!noObserved.ok && noObserved.field === "observed");
  const tooMany = buildPostmortem("t", { ...ok, toImprove: Array(LIMITS.items + 1).fill("x") });
  assert.ok(!tooMany.ok && tooMany.field === "toImprove");
  const tooManyFollowups = buildPostmortem("t", { ...ok, followups: Array(LIMITS.followups + 1).fill({ title: "s", kind: "issue" }) });
  assert.ok(!tooManyFollowups.ok && tooManyFollowups.field === "followups");
  assert.ok(!buildPostmortem("t", { ...ok, observed: "x".repeat(LIMITS.text + 1) }).ok);
});

test("« Modifier » reprend l'écrit, suites comprises ; « à écrire » part d'un formulaire vide", () => {
  assert.deepEqual(draftOf(undefined), emptyDraft());
  assert.deepEqual(draftOf({ status: "à écrire", wentWell: [], toImprove: [], followups: [] }), emptyDraft());
  const d = draftOf({ status: "écrit", outcome: "manqué", observed: "o", wentWell: ["a"], toImprove: ["b"], followups: [{ title: "s", kind: "carte", task: "p-2" }] });
  assert.deepEqual(d, { outcome: "manqué", observed: "o", wentWell: ["a"], toImprove: ["b"], followups: [{ title: "s", kind: "carte" }] });
});
