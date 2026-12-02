import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { SOURCE } from "../../../test/fixtures.ts";
import ChangeRepo from "./ChangeRepo.vue";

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
