import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Link from "./Link.vue";

const URL = "https://github.com/acme/produit/pull/12";
const link = (more = {}) => ({ id: 7, type: "pr", label: "La PR", name: "Le tableau", url: URL, at: "2026-11-09T10:00:00Z", actor: "id-1", actor_name: "card-13", questions: [], ...more });

test("a link says its title, where it points, who deposited it and when, and opens in another tab", async () => {
  const { find } = await mount(Link, { link: link() });
  assert.equal(find(".card-linkrow__title")!.textContent, "Le tableau");
  assert.match(find("small")!.textContent!, /^github\.com\/acme\/produit\/pull\/12 · card-13 · 09\/11 11:00$/);
  const open = find("[data-test=card-link-open]")!;
  assert.deepEqual([open.getAttribute("href"), open.getAttribute("target"), open.getAttribute("rel")], [URL, "_blank", "noopener noreferrer"]);
  assert.equal(find("[data-test=card-link-state]"), null, "no state read: none drawn");
});

test("a pull request shows what GitHub says of it: open, merged or closed", async () => {
  const shown = async (state: string) => (await mount(Link, { link: link(), read: { id: 7, kind: "pull", state, title: "" } })).find("[data-test=card-link-state]")?.textContent ?? null;
  assert.deepEqual([await shown("open"), await shown("merged"), await shown("closed"), await shown("")], ["Ouverte", "Fusionnée", "Fermée", null]);
});

test("a link named by its address takes GitHub's title; a title the depositor gave is kept", async () => {
  const read = { id: 7, kind: "pull", state: "open", title: "Board : déclarer une PR" };
  assert.equal((await mount(Link, { link: link({ name: URL }), read })).find(".card-linkrow__title")!.textContent, "Board : déclarer une PR");
  assert.equal((await mount(Link, { link: link(), read })).find(".card-linkrow__title")!.textContent, "Le tableau");
  assert.equal((await mount(Link, { link: link({ name: URL }) })).find(".card-linkrow__title")!.textContent, URL);
});

const read = (kind: string, more = {}) => ({ id: 7, kind, state: "", title: "", ...more });

test("each link says its source, by an icon of its own and a label, and the open button names it", async () => {
  const seen = async (kind?: string, url = URL) => {
    const { find } = await mount(Link, { link: link({ url }), read: kind ? read(kind) : undefined });
    return [find(".card-linkrow__icon")!.getAttribute("data-icon"), find(".card-linkrow__source")!.textContent, find("[data-test=card-link-open]")!.getAttribute("aria-label")];
  };
  assert.deepEqual(await seen("pull"), ["i-lucide-git-pull-request", "PR GitHub", "Ouvrir PR GitHub : Le tableau (nouvel onglet)"], "a pull request GitHub cannot say anything of is still one");
  assert.deepEqual(await seen("notion", "https://www.notion.so/x"), ["i-debussy-notion", "Notion", "Ouvrir Notion : Le tableau (nouvel onglet)"]);
  assert.deepEqual(await seen("claude", "https://claude.site/x"), ["i-debussy-claude", "Claude", "Ouvrir Claude : Le tableau (nouvel onglet)"]);
  assert.deepEqual(await seen("link", "https://example.org"), ["i-lucide-link", "Lien", "Ouvrir Lien : Le tableau (nouvel onglet)"]);
  assert.deepEqual(await seen(), ["i-lucide-link", "Lien", "Ouvrir Lien : Le tableau (nouvel onglet)"], "nothing read yet: a link");
});

test("only a pull request carries a state: no pill for any other source, not even an unknown one", async () => {
  const pill = async (kind: string, state: string) => (await mount(Link, { link: link(), read: read(kind, { state }) })).find("[data-test=card-link-state]");
  assert.ok(await pill("pull", "open"));
  for (const kind of ["notion", "claude", "link"]) {
    assert.equal(await pill(kind, ""), null, kind);
    assert.equal(await pill(kind, "open"), null, `${kind}: a state is a pull request's alone`);
  }
});

test("a link offers « Commenter l'ensemble » when it is commentable, and buffers the comment with its address's line", async () => {
  assert.equal((await mount(Link, { link: link() })).find("[data-test=whole-open]"), null);
  const { find, emitted } = await mount(Link, { link: link(), commentable: true, version: 2 });
  (find("[data-test=whole-open]") as HTMLElement).click();
  await new Promise((r) => setTimeout(r, 0));
  const field = find("[data-test=whole-composer] textarea") as HTMLTextAreaElement;
  field.value = "À fusionner.";
  field.dispatchEvent(new Event("input"));
  await new Promise((r) => setTimeout(r, 0));
  find("[data-test=whole-composer]")!.dispatchEvent(new Event("submit", { cancelable: true }));
  await new Promise((r) => setTimeout(r, 0));
  assert.deepEqual(emitted.buffer, [[{ artifact: 7, text: "À fusionner.", type: "pr", version: 2 }]]);
});

const MERGE = { artifact: 7, number: 12, title: "Le tableau", base: "main", recipe: "fusion", label: "Fusion", command: ["gh", "pr", "merge"], state: "ready" as const, blocked: "" as const, by: "", by_name: "", at: "", code: null, outcome: "" as const, tail: "" };

test("a pull request with a merge shows the same button as the Changes tab, and confirming asks to merge this deposit", async () => {
  const { find, emitted } = await mount(Link, { link: link(), read: { ...read("pull", { state: "open" }), merge: MERGE } });
  assert.ok(find("[data-test=card-merge]"), "the button sits beside the link");
  (find("[data-test=card-merge-go]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.merge, [[7]]);
});

test("no button without a merge (no recipe, or no longer open), and a failed attempt shows its block under the link", async () => {
  assert.equal((await mount(Link, { link: link(), read: { ...read("pull", { state: "open" }), merge: null } })).find("[data-test=card-merge]"), null);
  assert.equal((await mount(Link, { link: link(), read: read("pull", { state: "open" }) })).find("[data-test=card-merge]"), null);
  const failed = { ...MERGE, state: "failed" as const, outcome: "failed" as const, code: 1, tail: "no" };
  assert.ok((await mount(Link, { link: link(), read: { ...read("pull", { state: "open" }), merge: failed } })).find("[data-test=card-merge-failure]"));
});
