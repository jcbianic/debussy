import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { CloneBranch } from "../../utils/cardClone.ts";
import ClonePanel from "./ClonePanel.vue";

const state = { path: "/w/a", answered: true, missing: false, modified: 3, conflict: false, operation: "" as const };
const branch = (extra: Partial<CloneBranch> = {}): CloneBranch => ({ name: "card-7-x", side: "rest", stays: "", current: false, commit: "abc1234", subject: "Corrige le tronc", committed_at: "2026-12-01T10:00:00Z", ahead: 4, behind: 12, upstream: "origin/card-7-x", gone: false, unpushed: 0, worktree: "", state: null, card: 0, card_title: "", pull_url: "", sessions: [], own: true, armable: null, ...extra });
const props = (b: CloneBranch) => ({ branch: b, trunk: "next", now: Date.parse("2026-12-01T12:00:00Z"), readAt: "2026-12-01T11:59:00Z", fetched: "il y a 2 h" });
/** The words of an element, one space between the nodes: the gap between them is the CSS's. */
const text = (el: Element | null): string => {
  const words: string[] = [];
  const walk = (n: Node) => (n.nodeType === 3 ? words.push(n.textContent!) : n.childNodes.forEach(walk));
  walk(el!);
  return words.join(" ").replace(/\s+/g, " ").trim();
};
const session = (id: string, status: string, label = id) => ({ id, name: id, label, status, archived: false });

test("a branch with a worktree says its path, copiable, and the state read of it", async () => {
  const { find, emitted } = await mount(ClonePanel, props(branch({ side: "work", worktree: "/w/a", state })));
  assert.equal(text(find("[data-test=panel-path]")), "/w/a");
  assert.match(find("[data-test=panel-state]")!.getAttribute("title")!, /3 fichiers modifiés/);
  (find("[data-test=panel-copy]") as HTMLElement).click();
  assert.deepEqual(emitted.copy, [["/w/a"]]);
});

test("a branch without a worktree says none, and has no path to copy", async () => {
  const { find } = await mount(ClonePanel, props(branch()));
  assert.equal(text(find("[data-test=panel-worktree]")), "Worktree aucun");
  assert.equal(find("[data-test=panel-copy]"), null);
});

test("a worktree whose folder is gone is said so, and keeps its path", async () => {
  const { find } = await mount(ClonePanel, props(branch({ side: "work", worktree: "/w/gone", state: { ...state, path: "/w/gone", missing: true } })));
  assert.match(text(find("[data-test=panel-worktree]")), /\/w\/gone.*dossier disparu/);
});

test("the last commit says its sha, its subject and its age; the distances are those against the trunk", async () => {
  const { find } = await mount(ClonePanel, props(branch()));
  assert.match(text(find("[data-test=panel-commit]")), /abc1234 Corrige le tronc il y a 2 h/);
  assert.match(text(find("[data-test=panel-against]")), /Contre next ↑4 en avance ↓12 en retard/);
});

test("the upstream is none, deleted, to push or all pushed", async () => {
  const says = async (b: CloneBranch) => text((await mount(ClonePanel, props(b))).find("[data-test=panel-upstream]"));
  assert.match(await says(branch({ upstream: "" })), /aucun : jamais poussée/);
  assert.match(await says(branch({ gone: true })), /origin\/card-7-x supprimé sur origin/);
  assert.match(await says(branch({ unpushed: 2 })), /origin\/card-7-x ⇡ 2 à pousser/);
  assert.match(await says(branch()), /origin\/card-7-x tout est poussé/);
});

test("a card is a link to its page, with its title, its pull request when filed, and its live sessions", async () => {
  const tied = branch({ side: "work", card: 7, card_title: "Faire x", pull_url: "https://example.test/pull/9", sessions: [session("s1", "running", "Ravel"), session("s2", "held", "Bach")] as never });
  const { find, findAll } = await mount(ClonePanel, props(tied));
  const card = find("[data-test=panel-card]")!;
  assert.equal(card.getAttribute("href"), "/cards/7");
  assert.match(text(card), /#7 Faire x/);
  assert.equal(find("[data-test=panel-pull-link]")!.getAttribute("href"), "https://example.test/pull/9");
  assert.deepEqual(findAll("[data-test=panel-session] a").map((a) => a.getAttribute("href")), ["/observability/sessions/s1", "/observability/sessions/s2"]);
});

test("a card without a pull request says it is not filed; a branch with no card says no card aims at it", async () => {
  const a = await mount(ClonePanel, props(branch({ card: 7, card_title: "Faire x" })));
  assert.match(text(a.find("[data-test=panel-pull]")), /pas encore déposée/);
  assert.match(text(a.find("[data-test=panel-sessions]")), /Aucune session en vie/);
  const b = await mount(ClonePanel, props(branch()));
  assert.match(text(b.find("[data-test=panel-nocard]")), /Aucune carte ouverte ne vise cette branche/);
  assert.equal(b.find("[data-test=panel-card]"), null);
});

test("the close button asks to close", async () => {
  const { find, emitted } = await mount(ClonePanel, props(branch()));
  (find("[data-test=panel-close]") as HTMLElement).click();
  assert.equal(emitted.close?.length, 1);
});
