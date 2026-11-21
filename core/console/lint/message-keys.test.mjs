// The type of the message keys (ADR 0082) is written from the French catalogues of the layers that are on, so that a brick's `tk("session.…")`
// is checked without the shell importing the brick's catalogue (layer-calls, ADR 0057): modules/message-keys.ts writes it at `nuxt prepare`.
import { test } from "node:test";
import assert from "node:assert/strict";
import { messageKeyDeclaration } from "./message-keys.mjs";

test("the declaration is the union of the keys of every catalogue, sorted, under a global type the shell's MessageKey reads", () => {
  const text = messageKeyDeclaration([{ shell: { ask: { optional: "x" } } }, { session: { title: "Sessions", tabs: { chat: "Conversation" } } }]);
  assert.match(text, /declare global \{\s*type DebussyMessageKey =\s*\| "session\.tabs\.chat"\s*\| "session\.title"\s*\| "shell\.ask\.optional";\s*\}/);
});

test("a catalogue-less console has no key at all, not every string", () => {
  assert.match(messageKeyDeclaration([]), /type DebussyMessageKey = never;/);
});
