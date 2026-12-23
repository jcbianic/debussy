// A name used in a composable getter before its `const` is a ReferenceError on the server (a 500 on a direct load): the names `useBoard` hands to the page are taken first.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

const [script, template] = readFileSync(new URL("./pages/boards/[id]/index.vue", import.meta.url), "utf8").split("</script>") as [string, string];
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

test("638:C3 656:C4 the board page asks for the drains and the clone's alert after every read it draws from", () => {
  const read = lines.find((l) => l.startsWith("const read = Promise.all("));
  for (const one of ["b.whole", "readAnswered(recruited.ready)", "readAnswered(veille.ready)"]) assert.ok(read?.includes(one), `\`read\` holds ${one}`);
  for (const asker of ["const drained = useBoardDrains(", "const cloneAlert = useCardCloneAlert("]) {
    assert.match(lines.find((l) => l.startsWith(asker)) ?? "", /, read\);/, `${asker} waits for \`read\``);
  }
});

test("the figures are read by their section alone: a folded rail asks for none, and an open one after the reads the page awaits, and before what it asks for last", () => {
  assert.doesNotMatch(script, /useBoardStats/);
  assert.match(template, /<BaseFold [^>]*name="board-page-stats"[^>]*>\s*<BoardStatsRegion [^>]*@asked="b\.asked" \/>\s*<\/BaseFold>/);
});
