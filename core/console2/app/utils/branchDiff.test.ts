// Proposition 2026-11-03-d10 : à « À valider », la passerelle sert le diff de la branche de la carte (`source: "branch"`) et les retours
// envoyés (`comments`) ; la fiche en fait l'onglet Diff, ses retours « envoyés » puis « pris en compte », et une carte livrée reste en lecture seule.
import { test } from "node:test";
import assert from "node:assert/strict";
import type { CardDetailView } from "@contract";
import { toCardDetail } from "./cardView.ts";

const NOW = Date.parse("2026-11-03T12:00:00Z");
const base: CardDetailView = {
  task: "2026-11-03-d10", rev: "r1",
  diff: { source: "branch", ref: "improve-2026-11-03-d10 @ abc1234", files: [
    { path: "console2/x.ts", status: "modified", added: 1, removed: 1, hunks: [{ header: "@@ -1,2 +1,2 @@", lines: [{ t: "ctx", text: "a" }, { t: "del", text: "b" }, { t: "add", text: "B" }] }] },
  ] },
  comments: [
    { id: "c0", file: "console2/x.ts", hunk: 0, line: 2, text: "pourquoi B ?", at: "2026-11-03T11:50:00Z", status: "sent" },
    { id: "c1", file: "console2/x.ts", hunk: 0, line: 1, text: "garder b", at: "2026-11-03T11:00:00Z", status: "considered", consumedIteration: 2 },
  ],
};

test("une carte à valider a son onglet Diff : la branche et sa tête, jamais « proposé »", () => {
  const d = toCardDetail(base, NOW);
  assert.equal(d.diff?.label, "Branche improve-2026-11-03-d10 @ abc1234");
  assert.equal(d.diff?.proposed, false);
  assert.deepEqual(d.diff?.files.map((f) => [f.path, f.add, f.del]), [["console2/x.ts", 1, 1]]);
});

test("les retours envoyés reviennent ancrés, envoyés puis pris en compte à leur itération", () => {
  const cs = toCardDetail(base, NOW).comments!;
  assert.deepEqual(cs.map((c) => [c.file, c.hunk, c.line, c.status, c.consumedIteration]), [["console2/x.ts", 0, 2, "sent", undefined], ["console2/x.ts", 0, 1, "considered", 2]]);
  assert.equal(cs[0]!.atMin, 10);
});

test("une carte sans branche n'a ni diff ni retours ; une carte livrée a son post-mortem (DiffPane : lecture seule)", () => {
  const d = toCardDetail({ task: "t", rev: "r" }, NOW);
  assert.equal(d.diff, undefined);
  assert.equal(d.comments, undefined);
  const delivered = toCardDetail({ ...base, diff: { ...base.diff!, source: "delivered", ref: "abc1234" }, postmortem: { status: "à écrire" } }, NOW);
  assert.equal(delivered.diff?.label, "Livré : abc1234");
  assert.ok(delivered.core?.postmortem);
});
