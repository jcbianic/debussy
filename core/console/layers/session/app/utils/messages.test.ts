// The shell's `tk` knows a brick's keys (ADR 0080), from one `nuxt prepare` (modules/message-keys.ts): `pnpm typecheck` runs this file's lines.
import { test } from "node:test";
import assert from "node:assert/strict";
import { tk } from "../../../../app/utils/i18n.ts";
import { SESSIONS_COMMANDS } from "./sessions.ts";

test("a key of the session's catalogue is a key, and the page's commands carry theirs", () => {
  assert.equal(tk("session.title"), "session.title");
  assert.equal(SESSIONS_COMMANDS.page, "session.title");
});

test("a key the session's catalogue does not have is refused, at typecheck", () => {
  // @ts-expect-error session.nope is in no catalogue: remove this line and `pnpm typecheck` fails.
  assert.equal(tk("session.nope"), "session.nope");
});
