import { test } from "node:test";
import assert from "node:assert/strict";
import { tk } from "./i18n.ts";

test("tk hands a key back as it was given: marked, not translated", () => {
  assert.equal(tk("shell.ask.optional"), "shell.ask.optional");
});

test("tk refuses a key the catalogue does not have, at typecheck", () => {
  // @ts-expect-error shell.nope is in no catalogue: remove this line and `pnpm typecheck` fails.
  assert.equal(tk("shell.nope"), "shell.nope");
});
