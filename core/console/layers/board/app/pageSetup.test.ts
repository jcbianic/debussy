// A page's setup runs top to bottom, and a composable's first read calls its getters at once (on the server, to await the read): a name used in such a getter before its
// `const` is a ReferenceError there, a 500 on a direct load (`?view=delivered`, card 280). The names `useBoard` hands to the page must be taken before any line uses them.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

const script = readFileSync(new URL("./pages/boards/[id]/index.vue", import.meta.url), "utf8").split("</script>")[0]!;
const lines = script.split("\n");
const taken = lines.findIndex((l) => /^const \{[^}]*\} = b;/.test(l));
const names = lines[taken]!.match(/^const \{([^}]*)\}/)![1]!.split(",").map((n) => n.trim());

test("the names taken from useBoard are declared before the first line that uses them", () => {
  assert.ok(taken > 0);
  const early = lines.slice(0, taken).flatMap((l, i) => (/^\s*\/\//.test(l) ? [] : names.filter((n) => new RegExp(`(?<![.\\w])${n}\\.value\\b`).test(l)).map((n) => `line ${i + 1}: ${n}`)));
  assert.deepEqual(early, []);
});
