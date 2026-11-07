import { test } from "node:test";
import assert from "node:assert/strict";
import { parseReleaseCommand } from "../../contract-guildery/releases.ts";
import { reviewAnswerCommand } from "./releaseOps.ts";

test("reviewAnswerCommand : la commande que la passerelle sait lire, note rognée et omise si vide", () => {
  for (const v of ["fix", "issue", "accept", "dig"] as const) assert.deepEqual(parseReleaseCommand(reviewAnswerCommand("1.6.0", "f1", v)), { kind: "review-answer", id: "1.6.0", finding: "f1", verdict: v });
  assert.deepEqual(reviewAnswerCommand("1.6.0", "f1", "issue", "  suite  "), { kind: "review-answer", id: "1.6.0", finding: "f1", verdict: "issue", note: "suite" });
  assert.equal("note" in reviewAnswerCommand("1.6.0", "f1", "fix", "   "), false);
});
