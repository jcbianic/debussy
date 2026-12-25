import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { settle, startEach } from "../../../../../test/composable.ts";
import Versions from "./Versions.vue";

startEach(import.meta.url);

const version = (commit: string, more = {}) => ({ commit, at: "2026-12-25T10:32:00Z", subject: `sujet ${commit}`, body: "", created: false, added: 1, removed: 1, lines: ["@@ -1 +1 @@", "-limit = 2", "+limit = 3"], authors: [], ...more });
const text = (e: Element | null) => e!.textContent!.replace(/\s+/g, " ").trim();

test("677:C2 a version unfolds on its commit, the rest of its message and its lines added and removed; two stay open together", async () => {
  const { findAll } = await mount(Versions, { versions: [version("bbbbbbb", { body: "parce que la file débordait" }), version("aaaaaaa")], owners: {} });
  assert.equal(findAll("pre.diff").length, 0);
  for (const head of findAll(".disclosure__head")) (head as HTMLButtonElement).click();
  await settle();
  const [first, second] = findAll("[data-test=board-version]");
  assert.match(text(first!.querySelector(".board-version__facts")), /bbbbbbb/);
  assert.match(text(first!.querySelector(".board-version__why")), /parce que la file débordait/);
  assert.equal(second!.querySelector(".board-version__why"), null);
  assert.deepEqual([...first!.querySelectorAll("pre.diff > span")].map((l) => [l.getAttribute("data-kind"), l.textContent!.trim()]), [["hunk", "@@ -1 +1 @@"], ["del", "-limit = 2"], ["add", "+limit = 3"]]);
  assert.ok(second!.querySelector("pre.diff"));
});

test("a version's line says when, what and how much: the date, the message, the lines added and removed", async () => {
  const { findAll } = await mount(Versions, { versions: [version("bbbbbbb", { added: 22, removed: 0 })], owners: {} });
  const head = findAll(".disclosure__head")[0]!;
  assert.match(text(head.querySelector(".board-version__at")), /^25\/12 \d\d:32$/);
  assert.equal(text(head.querySelector(".board-version__text")), "sujet bbbbbbb");
  const delta = [...head.querySelectorAll(".board-version__delta > span")].map((s) => [s.textContent!.trim(), s.hasAttribute("data-zero")]);
  assert.deepEqual(delta, [["+22", false], ["−0", true]]);
});

const owners = { card: (ref: string, name: string) => ({ icon: "i", label: `#${ref} ${name}`, to: `/cards/${ref}` }) };
const by = (author: string, author_name: string, more = {}) => ({ author, author_name, persona: null, place: "", place_name: "", ...more });
const vivaldi = by("6897e4fa", "Vivaldi", { persona: { id: "vivaldi", name: "Vivaldi", has_face: true, title: "", description: "", department: "" }, place: "card:688", place_name: "Lire l'historique" });
const unfold = async (authors: unknown[]) => {
  const view = await mount(Versions, { versions: [version("bbbbbbb", { authors })], owners });
  (view.find(".disclosure__head") as HTMLButtonElement).click();
  await settle();
  return view;
};

test("677:C3 an agent's version says its face, its name and its card on the line, and unfolded links to that card, its title in a tip", async () => {
  const { find } = await unfold([vivaldi]);
  assert.equal(text(find(".disclosure__head .board-version__who")), "Vivaldi · carte 688");
  assert.equal(find(".disclosure__head .board-version__who img")!.getAttribute("src"), "/api/agents/vivaldi/face");
  const link = find(".board-version__facts a")!;
  assert.deepEqual([text(link), link.getAttribute("href"), link.getAttribute("title")], ["carte 688", "/cards/688", "Lire l'historique"]);
});

test("677:C5 two authors of one version are both named, their faces one over the other, each with its card unfolded", async () => {
  const { find, findAll } = await unfold([by("director", "director"), vivaldi]);
  assert.equal(text(find(".disclosure__head .board-version__who")), "DDirecteur, Vivaldi");
  assert.equal(findAll(".board-version__faces > *").length, 2);
  assert.equal(find(".disclosure__head .board-version__who")!.getAttribute("title"), "Directeur ; Vivaldi, carte 688");
  assert.deepEqual(findAll(".board-version__author").map((a) => text(a)), ["DDirecteur", "Vivaldi · carte 688"]);
});

test("677:C6 without an author, or with one this machine does not know, the line is greyed and says so, and no key is drawn", async () => {
  for (const [authors, said] of [[[], "auteur non enregistré"], [[by("6897e4fa-9e3a", "")], "session inconnue ici"]] as const) {
    const { find, findAll, unmount } = await mount(Versions, { versions: [version("bbbbbbb", { authors }), version("aaaaaaa", { authors: [vivaldi] })], owners });
    const who = find(".disclosure__head .board-version__who")!;
    assert.equal(text(who), said);
    assert.ok(who.hasAttribute("data-none"));
    (findAll(".disclosure__head")[0] as HTMLButtonElement).click();
    await settle();
    assert.equal(text(findAll(".board-version__facts > span")[0]!), said);
    assert.doesNotMatch(document.body.textContent!, /6897e4fa/);
    unmount();
  }
});
