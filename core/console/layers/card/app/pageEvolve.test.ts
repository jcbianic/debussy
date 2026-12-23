// the card's page is an orchestrator no test mounts (it reads, acts and awaits Nuxt), so its wiring is read from its source
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

const template = readFileSync(new URL("./pages/cards/[id]/index.vue", import.meta.url), "utf8").split("</script>")[1]!;
const tags = [...template.matchAll(/<([A-Z]\w+)((?:"[^"]*"|[^">])*)>/g)].map(([, name, attrs]) => ({ name: name!, attrs: attrs! }));
const having = (attr: RegExp) => tags.filter((tag) => attr.test(tag.attrs)).map((tag) => tag.name);

test("654:C5 the component the card's page offers the evolution to is the one it listens to", () => {
  assert.deepEqual(having(/(?<![\w-]):evolve=/), ["CardRail"]);
  assert.deepEqual(having(/(?<![\w-])@evolve=/), ["CardRail"]);
});
