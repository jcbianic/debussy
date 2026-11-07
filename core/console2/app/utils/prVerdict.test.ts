import assert from "node:assert/strict";
import { test } from "node:test";
import { prVerdictCommand, sendPrVerdict } from "./prVerdict.ts";

test("la note est facultative pour approuver et mettre en attente, obligatoire pour changements et question", () => {
  assert.deepEqual(prVerdictCommand("1.4.0", 12, "approve", " "), { command: { kind: "pr-verdict", id: "1.4.0", pr: 12, verdict: "approve" } });
  assert.deepEqual(prVerdictCommand("1.4.0", 12, "hold", " attends "), { command: { kind: "pr-verdict", id: "1.4.0", pr: 12, verdict: "hold", note: "attends" } });
  assert.deepEqual(prVerdictCommand("1.4.0", 12, "changes", "  "), { field: "note" });
  assert.deepEqual(prVerdictCommand("1.4.0", 12, "question", ""), { field: "note" });
  assert.ok("command" in prVerdictCommand("1.4.0", 12, "question", "pourquoi ?"));
  assert.deepEqual(prVerdictCommand("1.4.0", 12, null, "x"), { field: "verdict" });
  assert.deepEqual(prVerdictCommand("1.4.0", 12, "approve", "x".repeat(3001)), { field: "note" });
});

test("sendPrVerdict rend le reçu, un refus tel quel, et un reçu d'indisponibilité sur une panne", async () => {
  const c = { kind: "pr-verdict" as const, id: "1.4.0", pr: 12, verdict: "approve" as const };
  const sent: unknown[] = [];
  assert.deepEqual(await sendPrVerdict(async (x) => { sent.push(x); return { ok: true, task: "1.4.0", rev: 2 }; }, c), { ok: true, task: "1.4.0", rev: 2 });
  assert.deepEqual(sent, [c]);
  const refused = { ok: false, error: { code: "conflict", message: "déjà envoyé à l'instant (PR #12, approve) : le maestro le traite" } };
  assert.deepEqual(await sendPrVerdict(async () => refused, c), refused);
  assert.deepEqual(await sendPrVerdict(async () => { throw new Error("réseau coupé"); }, c), { ok: false, error: { code: "unavailable", message: "réseau coupé" } });
  assert.equal((await sendPrVerdict(async () => "<html>", c)).ok, false);
});
