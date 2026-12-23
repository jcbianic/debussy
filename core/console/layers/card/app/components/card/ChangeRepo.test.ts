import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { nuxt } from "../../../../../test/nuxt.ts";
import { SOURCE } from "../../../test/fixtures.ts";
import ChangeRepo from "./ChangeRepo.vue";
import type { CardMergeView } from "../../utils/cards.ts";

test("the head draws base ← head in mono, the source's icon and the counts", async () => {
  const { find } = await mount(ChangeRepo, { source: SOURCE });
  const refs = find("[data-test=card-repo] code.mono")!;
  assert.match(refs.textContent!, /origin\/HEAD\s*←\s*card-42/);
  assert.equal(find("[data-test=card-repo-source]")!.getAttribute("data-source"), "default");
  assert.equal(find("[data-test=card-repo-source]")!.getAttribute("data-muted"), "true");
  assert.match(find("[data-test=card-repo-counts]")!.textContent!, /2.*\+3.*−1/);
  assert.equal(find("[data-test=card-repo-notice]"), null);
});

test("each source has its icon, and the default alone is muted", async () => {
  for (const [source, muted] of [["pull", null], ["declared", null], ["parent", null], ["default", "true"]] as const) {
    const { find } = await mount(ChangeRepo, { source: { ...SOURCE, source } });
    assert.equal(find("[data-test=card-repo-source]")!.getAttribute("data-muted"), muted);
  }
});

test("a repository says its owner/name and its id on hover; one of no repository says the instance and has no hover", async () => {
  const none = (await mount(ChangeRepo, { source: { ...SOURCE, repository: "", repository_name: "" } })).find("[data-test=card-repo] b")!;
  assert.match(none.textContent!, /Dépôt de l'instance/);
  assert.equal(none.getAttribute("title"), null);
  const { find } = await mount(ChangeRepo, { source: SOURCE });
  assert.equal(find("[data-test=card-repo] b")!.textContent, "acme/app");
  assert.equal(find("[data-test=card-repo] b")!.getAttribute("title"), "app");
  assert.equal(find("[data-test=card-repo]")!.getAttribute("data-repo"), "app");
});

test("a missing base is struck, a warning says what, where it was looked for and what to fix, and « Relire » asks to read again", async () => {
  const source = { ...SOURCE, base: "origin/HEAD", missing: "base" as const, missing_from: "default" as const, looked: ["refs/remotes/origin/HEAD"], files: 0, added: 0, removed: 0 };
  const { find, emitted } = await mount(ChangeRepo, { source });
  assert.equal(find("[data-test=card-repo-base]")!.getAttribute("data-missing"), "true");
  assert.equal(find("[data-test=card-repo-head]")!.getAttribute("data-missing"), null);
  const notice = find("[data-test=card-repo-notice]")!;
  assert.equal(notice.getAttribute("data-tone"), "warn");
  assert.match(notice.textContent!, /Base origin\/HEAD introuvable/);
  assert.match(notice.textContent!, /Cherchée dans : refs\/remotes\/origin\/HEAD/);
  assert.match(notice.textContent!, /manque dans ce clone : ni origin\/HEAD, ni origin\/main/);
  assert.equal(find("[data-test=card-repo-none]"), null);
  (find("[data-test=card-repo-reread]") as HTMLButtonElement).click();
  assert.equal(emitted.reread?.length, 1);
});

test("what to fix follows where the missing base came from", async () => {
  const text = async (missing_from: "declared" | "pull") => (await mount(ChangeRepo, { source: { ...SOURCE, missing: "base", missing_from, looked: ["x"] } })).find("[data-test=card-repo-notice]")!.textContent!;
  assert.match(await text("declared"), /redéclare/);
  assert.match(await text("pull"), /changez sa branche cible/);
});

test("a base missing from the parent card is a warning that says so, and its source has its icon", async () => {
  const source = { ...SOURCE, source: "parent" as const, base: "card-231", missing: "base" as const, missing_from: "parent" as const, looked: ["card-231"], files: 0 };
  const { find } = await mount(ChangeRepo, { source });
  assert.equal(find("[data-test=card-repo-notice]")!.getAttribute("data-tone"), "warn");
  assert.match(find("[data-test=card-repo-notice]")!.textContent!, /carte mère/);
  assert.equal(find("[data-test=card-repo-source]")!.getAttribute("data-source"), "parent");
});

test("a missing head is a plain notice, not a warning", async () => {
  const source = { ...SOURCE, missing: "head" as const, missing_from: "default" as const, looked: ["refs/heads/card-42", "refs/heads/card-42-*"], files: 0 };
  const { find } = await mount(ChangeRepo, { source });
  const notice = find("[data-test=card-repo-notice]")!;
  assert.equal(notice.getAttribute("data-tone"), null);
  assert.match(notice.textContent!, /Tête card-42 introuvable/);
  assert.match(notice.textContent!, /refs\/heads\/card-42, refs\/heads\/card-42-\*/);
  assert.match(notice.textContent!, /normal tant que la branche n'est pas poussée/);
});

test("a missing head that has a pull request is a warning that says why, never « not pushed yet » (UX 33)", async () => {
  const source = { ...SOURCE, missing: "head" as const, missing_from: "default" as const, looked: ["refs/heads/card-42"], files: 0, pull: 464, pull_url: "https://github.com/acme/app/pull/464", pull_state: "merged" };
  const { find } = await mount(ChangeRepo, { source });
  const notice = find("[data-test=card-repo-notice]")!;
  assert.equal(notice.getAttribute("data-tone"), "warn");
  assert.equal(notice.querySelector("[data-test=card-repo-head-pulled]")!.textContent, "La PR #464 existe, mais sa branche manque dans ce clone : supprimée après la fusion, ou clone pas à jour.");
  assert.doesNotMatch(notice.textContent!, /normal tant que/);
  assert.equal(!!find("[data-test=card-repo-counts]"), false, "zeros nobody read are not counts");
});

test("a card at an atelier that has not pushed reads « carte sans branche », not a missing head", async () => {
  const source = { ...SOURCE, copied: true, missing: "head" as const, missing_from: "default" as const, looked: ["origin/card-42"], files: 0 };
  const text = (await mount(ChangeRepo, { source })).find("[data-test=card-repo-notice]")!.textContent!;
  assert.match(text, /Carte sans branche/);
  assert.doesNotMatch(text, /introuvable|clone/);
});

test("a diff read for a card at a runner says where, and nothing pushed says it too", async () => {
  const read = { ...SOURCE, copied: true, runner_name: "portable" };
  const { find } = await mount(ChangeRepo, { source: read });
  assert.match(find("[data-test=card-repo-runner]")!.textContent!, /à l'atelier portable/);
  const none = { ...read, missing: "head" as const, missing_from: "default" as const, looked: ["origin/card-42"], files: 0 };
  const text = (await mount(ChangeRepo, { source: none })).find("[data-test=card-repo-notice]")!.textContent!;
  assert.match(text, /À l'atelier portable : rien de poussé/);
  assert.equal((await mount(ChangeRepo, { source: SOURCE })).find("[data-test=card-repo-runner]"), null);
});

test("an unreadable clone is a warning that names no ref", async () => {
  const { find } = await mount(ChangeRepo, { source: { ...SOURCE, missing: "clone", looked: ["/c/app"], files: 0 } });
  const notice = find("[data-test=card-repo-notice]")!;
  assert.equal(notice.getAttribute("data-tone"), "warn");
  assert.match(notice.textContent!, /Clone illisible/);
  assert.match(notice.textContent!, /Git ne répond pas dans ce clone/);
});

test("with nothing missing and no file, it says there is no change", async () => {
  const { find } = await mount(ChangeRepo, { source: { ...SOURCE, files: 0, added: 0, removed: 0 } });
  assert.match(find("[data-test=card-repo-none]")!.textContent!, /Aucun changement/);
});

test("a pull request read is a numbered external link, one GitHub could not read says so", async () => {
  const read = { ...SOURCE, source: "pull" as const, pull: 412, pull_url: "https://github.com/acme/app/pull/412", pull_state: "open" };
  const link = (await mount(ChangeRepo, { source: read })).find("[data-test=card-repo-pull]")!;
  assert.match(link.textContent!, /PR #412/);
  assert.equal(link.getAttribute("href"), read.pull_url);
  assert.equal(link.getAttribute("target"), "_blank");
  assert.equal(link.getAttribute("rel"), "noopener");
  const unread = (await mount(ChangeRepo, { source: { ...read, pull_state: "" } })).find("[data-test=card-repo-pull]")!;
  assert.match(unread.textContent!, /PR #412 illisible/);
  assert.equal((await mount(ChangeRepo, { source: SOURCE })).find("[data-test=card-repo-pull]"), null);
});

test("a stale base carries a clock, with the age of the last fetch when it is known", async () => {
  assert.equal((await mount(ChangeRepo, { source: SOURCE })).find("[data-test=card-repo-stale]"), null);
  const unknown = (await mount(ChangeRepo, { source: { ...SOURCE, stale: true } })).find("[data-test=card-repo-stale]")!;
  assert.match(unknown.textContent!, /sans fetch récent/);
  const known = (await mount(ChangeRepo, { source: { ...SOURCE, stale: true, fetched_at: "2020-01-01T00:00:00Z" } })).find("[data-test=card-repo-stale]")!;
  assert.match(known.textContent!, /dernier fetch/);
});

test("a source says how long ago it was read, copy or clone, and a stale one says only its delay", async () => {
  assert.equal((await mount(ChangeRepo, { source: { ...SOURCE, fetched_at: "" } })).find("[data-test=card-repo-read]"), null);
  const clone = { ...SOURCE, fetched_at: "2020-01-01T00:00:00Z" };
  const read = (await mount(ChangeRepo, { source: clone, now: Date.now() })).find("[data-test=card-repo-read]")!;
  assert.match(read.textContent!, /Lue il y a \d+ j/);
  const copy = { ...clone, copied: true, clone: "acme/app" };
  assert.match((await mount(ChangeRepo, { source: copy, now: Date.now() })).find("[data-test=card-repo-read]")!.textContent!, /Lue il y a \d+ j/);
  assert.equal((await mount(ChangeRepo, { source: copy, now: Date.now() })).find("[data-test=card-repo-stale]"), null);
  const stale = await mount(ChangeRepo, { source: { ...clone, stale: true } });
  assert.equal(stale.find("[data-test=card-repo-read]"), null);
  assert.ok(stale.find("[data-test=card-repo-stale]"));
});

const PULLS = [
  { artifact: 7, number: 412, url: "https://github.com/acme/app/pull/412", state: "merged", title: "Le tri", read: false },
  { artifact: 9, number: 418, url: "https://github.com/acme/app/pull/418", state: "closed", title: "Le tri, bis", read: false },
  { artifact: 12, number: 421, url: "https://github.com/acme/app/pull/421", state: "open", title: "Le tri, ter", read: true },
];
const MANY = { ...SOURCE, source: "pull" as const, pull: 421, pull_url: PULLS[2]!.url, pull_state: "open", pulls: PULLS };

test("a repository with one pull request has no selector, only its « PR #n » link", async () => {
  const { find } = await mount(ChangeRepo, { source: { ...MANY, pulls: [] } });
  assert.equal(find("[data-test=card-repo-pulls]"), null);
  assert.match(find("[data-test=card-repo-pull]")!.textContent!, /PR #421/);
});

test("with several pull requests each is a link that keeps the address's query and names its artifact, the one read is current", async () => {
  nuxt.route.query = { vue: "diff", pull: "12" };
  const { find, findAll } = await mount(ChangeRepo, { source: MANY });
  const links = findAll("[data-test=card-repo-pulls] a[data-pull]");
  assert.deepEqual(links.map((a) => a.getAttribute("href")), ["?vue=diff&pull=7", "?vue=diff&pull=9", "?vue=diff&pull=12"]);
  assert.deepEqual(links.map((a) => a.getAttribute("aria-current")), [null, null, "true"]);
  assert.match(links[0]!.textContent!, /fusionnée.*#412/);
  assert.equal(links[0]!.getAttribute("title"), "#412 · Le tri · fusionnée");
  assert.deepEqual(links.map((a) => a.querySelector("[data-state]")!.getAttribute("data-state")), ["merged", "closed", "open"]);
  assert.equal(find("[data-test=card-repo-pulls] [role=group]")!.getAttribute("aria-label"), "PR lue dans acme/app");
  const out = find("[data-test=card-repo-pull]")!;
  assert.equal(out.getAttribute("href"), PULLS[2]!.url);
  assert.equal(out.getAttribute("aria-label"), "Ouvrir la PR #421 sur GitHub");
  nuxt.route.query = {};
});

test("while the diff is read the options cannot be taken", async () => {
  const idle = await mount(ChangeRepo, { source: MANY });
  assert.deepEqual(idle.findAll("a[data-pull]").map((a) => a.getAttribute("aria-disabled")), [null, null, null]);
  const { findAll } = await mount(ChangeRepo, { source: MANY, busy: true });
  assert.deepEqual(findAll("a[data-pull]").map((a) => a.getAttribute("aria-disabled")), ["true", "true", "true"]);
});

const FIVE = [
  { artifact: 3, number: 405, url: "https://github.com/acme/app/pull/405", state: "closed", title: "Un", read: false },
  { artifact: 5, number: 409, url: "https://github.com/acme/app/pull/409", state: "open", title: "Deux", read: false },
  ...PULLS,
];
const BEYOND = { ...MANY, pulls: FIVE };

test("beyond four pull requests the selector is a menu: its button says the one read, and no group of options is drawn", async () => {
  const { find } = await mount(ChangeRepo, { source: BEYOND });
  assert.equal(find("[data-test=card-repo-pulls] [role=group]"), null);
  const button = find("[data-test=card-repo-menu]")!;
  assert.match(button.textContent!, /#421/);
  assert.match(button.textContent!, /Le tri, ter/);
  assert.equal(button.querySelector("[data-state]")!.getAttribute("data-state"), "open");
  assert.equal(button.getAttribute("aria-label"), "PR lue dans acme/app : #421, ouverte. Choisir une autre PR");
  assert.equal(find("[data-test=card-repo-pull]")!.getAttribute("href"), FIVE[4]!.url);
});

test("four pull requests stay a group of options, not a menu", async () => {
  const { find, findAll } = await mount(ChangeRepo, { source: { ...MANY, pulls: FIVE.slice(1) } });
  assert.equal(find("[data-test=card-repo-menu]"), null);
  assert.equal(findAll("a[data-pull]").length, 4);
});

test("each item of the menu is a link that keeps the address's query and names its artifact, with its state, number, title and state in words, a tick on the one read", async () => {
  nuxt.route.query = { vue: "diff" };
  const { findAll } = await mount(ChangeRepo, { source: BEYOND });
  const items = findAll("[data-menu-item]");
  assert.deepEqual(items.map((a) => a.getAttribute("href")), ["?vue=diff&pull=3", "?vue=diff&pull=5", "?vue=diff&pull=7", "?vue=diff&pull=9", "?vue=diff&pull=12"]);
  assert.deepEqual(items.map((a) => a.querySelector("[data-state]")!.getAttribute("data-state")), ["closed", "open", "merged", "closed", "open"]);
  assert.match(items[2]!.textContent!, /#412/);
  assert.match(items[2]!.textContent!, /Le tri/);
  assert.match(items[2]!.textContent!, /fusionnée/);
  assert.deepEqual(items.map((a) => !!a.querySelector("[data-test=card-pulls-tick]")), [false, false, false, false, true]);
  nuxt.route.query = {};
});

test("after a choice in the menu the focus comes back to its button once the diff is read, not before", async () => {
  const { find, findAll, set } = await mount(ChangeRepo, { source: BEYOND });
  const button = find("[data-test=card-repo-menu]") as HTMLButtonElement;
  assert.equal(button.disabled, false);   // a disabled button would drop the focus
  (findAll("[data-menu-item]")[0] as HTMLElement).click();
  await set({ busy: true });
  assert.equal(button.getAttribute("aria-disabled"), "true");
  assert.notEqual(document.activeElement, button);
  await set({ busy: false });
  assert.equal(document.activeElement, button);
});

test("a menu that was not used does not take the focus when a read ends", async () => {
  const { find, set } = await mount(ChangeRepo, { source: BEYOND, busy: true });
  await set({ busy: false });
  assert.notEqual(document.activeElement, find("[data-test=card-repo-menu]"));
});

const MERGE: CardMergeView = { artifact: 5, number: 18, title: "Bouton", base: "main", recipe: "fusion", label: "Fusion", command: ["gh", "pr", "merge"], state: "ready", blocked: "", by: "", by_name: "", at: "", code: null, outcome: "", tail: "" };
const ONE = { ...SOURCE, pull: 18, pull_url: "https://github.com/acme/app/pull/18", pull_state: "open", artifact: 5, merge: MERGE };

test("the merge button follows the lone link of the pull request, and no repository without a merge has one", async () => {
  const { find } = await mount(ChangeRepo, { source: ONE });
  const link = find("[data-test=card-repo-pull]")!;
  assert.ok(link.compareDocumentPosition(find("[data-test=card-merge]")!) & Node.DOCUMENT_POSITION_FOLLOWING);
  assert.equal((await mount(ChangeRepo, { source: { ...ONE, merge: null } })).find("[data-test=card-merge]"), null);
});

test("with a selector the merge button follows it", async () => {
  const pulls = [5, 6].map((artifact) => ({ artifact, number: 10 + artifact, url: "u", state: "open", title: "t", read: artifact === 5 }));
  const { find } = await mount(ChangeRepo, { source: { ...ONE, pulls } });
  assert.ok(find("[data-test=card-repo-pulls]")!.compareDocumentPosition(find("[data-test=card-merge]")!) & Node.DOCUMENT_POSITION_FOLLOWING);
});

test("confirming asks to merge the pull request of that deposit, and a failure shows its block with « Réessayer » asking again", async () => {
  const failed = { ...ONE, merge: { ...MERGE, state: "failed" as const, outcome: "failed" as const, code: 1, tail: "no" } };
  const { find, emitted } = await mount(ChangeRepo, { source: failed });
  assert.ok(find("[data-test=card-merge-failure]"));
  (find("[data-test=card-merge-go]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.merge, [[5]]);
  (find("[data-test=card-merge-retry]") as HTMLButtonElement).click();
  await new Promise((r) => setTimeout(r, 0));
  assert.equal(find("[data-popover]")!.hasAttribute("data-open"), true);
});
