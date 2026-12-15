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

// 532: what draws the page's geometry is awaited in the browser too (a navigation keeps the page it leaves until this one is whole); only what sits behind a tab or a fold is the server's alone.
test("532 the board page awaits its geometry's reads on the client too, and the journal and the delivered ones on the server alone", () => {
  const awaits = lines.filter((l) => /^(if \(import\.meta\.server\) )?await Promise\.all\(/.test(l));
  const [always, server] = [awaits.find((l) => l.startsWith("await")), awaits.find((l) => l.startsWith("if (import.meta.server)"))];
  for (const read of ["b.ready", "recruited.ready", "veille.ready"]) assert.ok(always?.includes(read), `${read} is awaited at once, whatever the side`);
  for (const read of ["journal.ready", "delivered.settled"]) {
    assert.ok(server?.includes(read), `${read} is awaited on the server alone`);
    assert.ok(!always?.includes(read), `${read} must not hold the browser's draw`);
  }
});
