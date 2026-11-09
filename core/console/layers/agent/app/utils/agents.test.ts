import { test } from "node:test";
import assert from "node:assert/strict";
import { agentSessionPath } from "./agents.ts";

test("an agent leads to its current session's page, by its name, and nowhere while it has none", () => {
  assert.equal(agentSessionPath({ session: "id-0001", session_name: "lead-7" }), "/sessions/lead-7");
  assert.equal(agentSessionPath({ session: "id-0002", session_name: "a b" }), "/sessions/a%20b");
  assert.equal(agentSessionPath({ session: "", session_name: "" }), null);
});
