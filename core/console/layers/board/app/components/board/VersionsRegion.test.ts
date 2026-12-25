import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { mount } from "../../../../../test/mount.ts";
import { gateway, nuxt, settle, startEach } from "../../../../../test/composable.ts";
import VersionsRegion from "./VersionsRegion.vue";

startEach(import.meta.url);

const AT = "GET /api/boards/flux/versions";
const version = (commit: string, subject: string, created = false) => ({ commit, at: "2026-12-25T10:32:00Z", subject, body: "", created, added: 2, removed: 1, lines: ["@@ -1 +1,2 @@", "-a", "+b", "+c"], authors: [] });
const two = () => ({ absent: "", versions: [version("bbbbbbb", "board edit Flux"), version("aaaaaaa", "Flux naît", true)] });
const text = (e: Element | null) => e!.textContent!.replace(/\s+/g, " ").trim();

test("677:C1 the versions are listed in the order received, the one that creates the file marked so, their count above", async () => {
  gateway.on(AT, two);
  const { find, findAll } = await mount(VersionsRegion, { board: "flux", updated: "t1" });
  await settle();
  const rows = findAll("[data-test=board-version]").map((r) => text(r.querySelector(".board-version__text")));
  assert.deepEqual(rows, ["board edit Flux", "Flux naît"]);
  assert.deepEqual(findAll("[data-test=board-version]").map((r) => r.querySelector("[data-test=board-version-created]") !== null), [false, true]);
  assert.match(text(find("[data-test=board-versions-count]")), /^2 versions$/);
});

test("677:C8 without a list, each reason has its own text: no repository, never committed, a read that failed with its cause", async () => {
  const cases: [() => unknown, RegExp, string | null][] = [
    [() => ({ absent: "no_repository", versions: [] }), /Cette instance n'est pas un dépôt git : aucune version de ses boards n'est gardée\./, "info"],
    [() => ({ absent: "never_committed", versions: [] }), /Le fichier de ce board n'a pas encore été commité : sa première version apparaîtra ici\./, "info"],
    [() => { throw gateway.failure(409, "git n'a pas répondu en 10 s", "HISTORY"); }, /L'historique ne se lit pas : git n'a pas répondu en 10 s/, "bad"],
  ];
  for (const [i, [answer, said, tone]] of cases.entries()) {
    gateway.on(`GET /api/boards/b${i}/versions`, answer);
    const { find, unmount } = await mount(VersionsRegion, { board: `b${i}`, updated: "t1" });
    await settle();
    const notice = find("[data-test=board-versions-absent]")!;
    assert.match(text(notice), said);
    assert.equal(notice.getAttribute("data-tone"), tone);
    assert.equal(find("[data-test=board-versions]"), null);
    assert.equal(find("[data-test=board-versions-count]"), null);
    unmount();
  }
});

test("677:C9 unfolding every version sends one read and no more, and no button but the folds changes anything", async () => {
  gateway.on(AT, two);
  const { findAll } = await mount(VersionsRegion, { board: "flux", updated: "t1" });
  await settle();
  for (const head of findAll(".disclosure__head")) (head as HTMLButtonElement).click();
  await settle();
  assert.equal(findAll(".disclosure__body").length, 2);
  assert.deepEqual(findAll("button").filter((b) => !b.matches(".disclosure__head, [data-test=clamp-toggle]")), []);
  assert.deepEqual(gateway.calls.map((c) => `${c.method} ${c.path}`), [AT]);
});

test("677:C6 while no version has an author, it is said once above the list; no longer as soon as one does", async () => {
  gateway.on(AT, two);
  const { find, set } = await mount(VersionsRegion, { board: "flux", updated: "t1" });
  await settle();
  assert.match(text(find("[data-test=board-versions-unsigned]")), /auteur non enregistré/);
  gateway.on(AT, () => ({ absent: "", versions: [{ ...version("ccccccc", "x"), authors: [{ author: "director", author_name: "director", persona: null, place: "", place_name: "" }] }] }));
  await set({ updated: "t2" });
  await settle();
  assert.equal(find("[data-test=board-versions-unsigned]"), null);
});

test("the versions are read again once a publication of the draft ends: it moves no stamp of the board", async () => {
  let answer = two();
  gateway.on(AT, () => answer);
  const draft = ref({ outcome: { at: "", state: "publishing" } });
  nuxt.data.set("instance-draft", { data: draft, error: ref(null) });
  const { findAll } = await mount(VersionsRegion, { board: "flux", updated: "t1" });
  await settle();
  answer = { absent: "", versions: [version("ccccccc", "board edit Flux"), ...answer.versions] };
  draft.value = { outcome: { at: "2026-12-25T11:00:00Z", state: "published" } };
  await settle();
  assert.equal(findAll("[data-test=board-version]").length, 3);
});

test("the versions are read again when the board's definition changes", async () => {
  let answer = two();
  gateway.on(AT, () => answer);
  const { findAll, set } = await mount(VersionsRegion, { board: "flux", updated: "t1" });
  await settle();
  answer = { absent: "", versions: [version("ccccccc", "board edit Flux"), ...answer.versions] };
  await set({ updated: "t2" });
  await settle();
  assert.equal(findAll("[data-test=board-version]").length, 3);
});
