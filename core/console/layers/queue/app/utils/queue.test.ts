import { test } from "node:test";
import assert from "node:assert/strict";
import { queueStateWords } from "./queue.ts";

test("queueStateWords says each state of a job in French", () => {
  assert.equal(queueStateWords("queued"), "en attente");
  assert.equal(queueStateWords("running"), "en cours");
  assert.equal(queueStateWords("done"), "terminé");
  assert.equal(queueStateWords("cancelled"), "annulé");
  assert.equal(queueStateWords("expired"), "délai dépassé");
});
