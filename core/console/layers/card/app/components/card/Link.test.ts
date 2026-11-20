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
  const shown = async (state: string) => (await mount(Link, { link: link(), read: { id: 7, pull: true, state, title: "" } })).find("[data-test=card-link-state]")?.textContent ?? null;
  assert.deepEqual([await shown("open"), await shown("merged"), await shown("closed"), await shown("")], ["Ouverte", "Fusionnée", "Fermée", null]);
});

test("a link named by its address takes GitHub's title; a title the depositor gave is kept", async () => {
  const read = { id: 7, pull: true, state: "open", title: "Board : déclarer une PR" };
  assert.equal((await mount(Link, { link: link({ name: URL }), read })).find(".card-linkrow__title")!.textContent, "Board : déclarer une PR");
  assert.equal((await mount(Link, { link: link(), read })).find(".card-linkrow__title")!.textContent, "Le tableau");
  assert.equal((await mount(Link, { link: link({ name: URL }) })).find(".card-linkrow__title")!.textContent, URL);
});

test("a link has the link's icon, a pull request, as the domain says it, the pull request's", async () => {
  const icon = async (read?: object) => (await mount(Link, { link: link(), read })).find("[data-icon]")!.getAttribute("data-icon");
  assert.equal(await icon(), "i-lucide-link", "nothing read: a link");
  assert.equal(await icon({ id: 7, pull: false, state: "", title: "" }), "i-lucide-link");
  assert.equal(await icon({ id: 7, pull: true, state: "", title: "" }), "i-lucide-git-pull-request", "a pull request GitHub cannot say anything of is still one");
});
