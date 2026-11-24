import { test } from "node:test";
import assert from "node:assert/strict";
import { libraryKindLinks } from "./libraryKinds.ts";
import { tongueOf } from "../../test/i18n.ts";

test("the kinds the pages declare are links of the selector, in their order, and a page that declares none is not one", () => {
  const routes = [
    { path: "/library", meta: {} },
    { path: "/library/palettes", meta: { library: { label: "board.library.kind" as const, order: 20 } } },
    { path: "/library/boards", meta: { library: { label: "board.library.kind" as const, order: 10 } } },
  ];
  assert.deepEqual(libraryKindLinks(routes, tongueOf("fr")).map((l) => [l.to, l.label]), [["/library/boards", "Boards"], ["/library/palettes", "Boards"]]);
  assert.deepEqual(libraryKindLinks([], tongueOf("fr")), []);
});
