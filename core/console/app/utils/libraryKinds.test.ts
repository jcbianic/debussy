import { test } from "node:test";
import assert from "node:assert/strict";
import { libraryKindLinks, type LibraryKindMeta } from "./libraryKinds.ts";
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

test("a page says which kinds of the sources it counts, each by its message, in the reader's language; one that says none counts nothing", () => {
  const routes: { path: string; meta: { library: LibraryKindMeta } }[] = [
    { path: "/library/boards", meta: { library: { label: "board.library.kind" as const, kinds: { board: "board.library.count" as const } } } },
    { path: "/library/skins", meta: { library: { label: "instance.skins.kind" as const, order: 1, kinds: { palette: "instance.palettes.count" as const, style: "instance.styles.count" as const } } } },
    { path: "/library/other", meta: { library: { label: "board.library.kind" as const, order: 2 } } },
  ];
  const [boards, skins, other] = libraryKindLinks(routes, tongueOf("fr"));
  assert.deepEqual([1, 2].map((n) => boards!.kinds.board!(n)), ["1 board", "2 boards"]);
  assert.equal(skins!.label, "Skins");
  assert.deepEqual([1, 2].map((n) => skins!.kinds.palette!(n)), ["1 palette", "2 palettes"]);
  assert.deepEqual([1, 2].map((n) => skins!.kinds.style!(n)), ["1 style", "2 styles"]);
  assert.deepEqual(Object.keys(other!.kinds), []);
  const [, en] = libraryKindLinks(routes, tongueOf("en"));
  assert.equal(en!.kinds.palette!(2), "2 palettes");
});

test("a view declared apart (Sources, Updates) says so, and none else does; the views keep their order", () => {
  const routes = [
    { path: "/library/updates", meta: { library: { label: "board.library.kind" as const, order: 210, apart: true as const } } },
    { path: "/library/skills", meta: { library: { label: "instance.skins.kind" as const, order: 10 } } },
    { path: "/library/sources", meta: { library: { label: "board.library.kind" as const, order: 200, apart: true as const } } },
  ];
  assert.deepEqual(libraryKindLinks(routes, tongueOf("fr")).map((l) => [l.to, !!l.apart]), [["/library/skills", false], ["/library/sources", true], ["/library/updates", true]]);
});
