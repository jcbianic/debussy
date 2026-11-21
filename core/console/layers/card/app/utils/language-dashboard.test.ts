// What the card's dashboard counts, in the reader's language: each plural is tried at 0, 1 and 2, in French and in English.
import { test } from "node:test";
import assert from "node:assert/strict";
import { tongueOf } from "../../../../test/i18n.ts";

const fr = tongueOf("fr");
const en = tongueOf("en");

test("the panel's counts of versions and files agree at 0, 1 and 2, in French and in English", () => {
  // eslint-disable-next-line @intlify/vue-i18n/no-dynamic-keys -- each plural of the list, at 0, 1 and 2
  const said = (tongue: typeof en, key: string) => [0, 1, 2].map((n) => tongue.t(key as never, { n }));
  assert.deepEqual(said(en, "card.dash.versions"), ["0 versions", "1 version", "2 versions"]);
  assert.deepEqual(said(fr, "card.dash.versions"), ["0 version", "1 version", "2 versions"]);
  assert.deepEqual(said(en, "card.versions.files"), ["0 files", "1 file", "2 files"]);
  assert.deepEqual(said(fr, "card.versions.files"), ["0 fichier", "1 fichier", "2 fichiers"]);
});
