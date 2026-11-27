import { test } from "node:test";
import assert from "node:assert/strict";
import { cardJobPath } from "./cardRecipe.ts";

test("a job is read on the queue's page by its number", () => assert.equal(cardJobPath(412), "/observability/queue?job=412"));
