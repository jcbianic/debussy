import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { InstanceAligned, InstanceRepository } from "../../utils/instance.ts";
import Pill from "./RepositoryPill.vue";

const NOW = Date.parse("2026-11-09T12:00:00Z");
const repo = (o: Partial<InstanceRepository> = {}): InstanceRepository => ({
  state: "tracked", folder: "/home/me/medicis", commit: "7afe0e8", branch: "main", upstream: "origin/main", behind: 0, ahead: 0, modified: 0, incoming: [], command: "", gap: "",
  fetched_at: "2026-11-09T11:56:00Z", checked_at: "2026-11-09T11:56:00Z", failed: false, read_at: "2026-11-09T11:59:00Z", ...o,
});
const incoming = [{ commit: "a1b2c3d", subject: "Carte 340 : agent X", when: "2026-11-09T10:00:00Z" }];
const behind = repo({ gap: "behind", behind: 1, incoming, command: "git -C /home/me/medicis pull --ff-only" });
const props = (r: InstanceRepository | null, o: Record<string, unknown> = {}) => ({ repository: r, clock: () => NOW, checking: false, failure: "", pulling: false, pulled: null, refusal: "", ...o });
const text = (el: Element | null) => el!.textContent!.replace(/\s+/g, " ").trim();

test("343:C1 the pill shows ↓1 and its popover lists the commit to pull", async () => {
  const { find } = await mount(Pill, props(behind));
  const pill = find("[data-test=repository-pill]")!;
  assert.equal(pill.getAttribute("data-tone"), "warn");
  assert.equal(pill.getAttribute("aria-label"), "Dépôt de l'instance : 1 commit à tirer");
  assert.equal(text(find("[data-test=repository-behind]")), "1");
  assert.equal(find("[data-test=repository-behind] [data-icon]")!.getAttribute("data-icon"), "i-lucide-arrow-down");
  assert.equal(text(find("[data-test=repository-incoming]")), "a1b2c3dCarte 340 : agent Xil y a 2 h");
  assert.equal(text(find("[data-test=repository-checked]")), "Vérifié il y a 4 min");
  assert.equal(text(find("[data-test=repository-command]")), "git -C /home/me/medicis pull --ff-only");
  assert.equal(find("[data-test=repository-link]")!.getAttribute("href"), "/instance");
  assert.equal(find("[data-test=repository-rebase]"), null);
});

test("343:C3 ahead alone is neutral, both sides warn and explain the rebase", async () => {
  const { find, set } = await mount(Pill, props(repo({ gap: "ahead", ahead: 1 })));
  assert.equal(find("[data-test=repository-pill]")!.getAttribute("data-tone"), "neutral");
  assert.equal(find("[data-test=repository-behind]"), null);
  assert.equal(text(find("[data-test=repository-here]")), "1 commit ici, pas poussé");
  assert.equal(find("[data-test=repository-command]"), null);
  await set(props(repo({ gap: "both", behind: 3, ahead: 1, incoming, command: "git -C /m pull --rebase" })));
  assert.equal(find("[data-test=repository-pill]")!.getAttribute("data-tone"), "warn");
  assert.equal(find("[data-test=repository-pill]")!.getAttribute("aria-label"), "Dépôt de l'instance : 3 commits à tirer, 1 non poussé");
  assert.equal(text(find("[data-test=repository-behind]")), "3");
  assert.equal(text(find("[data-test=repository-ahead]")), "1");
  assert.ok(find("[data-test=repository-rebase]"));
});

test("343:C4 modified files alone draw no pill, and the popover counts them beside a gap", async () => {
  const { find, set } = await mount(Pill, props(repo({ modified: 2 })));
  assert.equal(find("[data-test=repository-pill]"), null);
  await set(props({ ...behind, modified: 2 }));
  assert.equal(text(find("[data-test=repository-modified]")), "2 fichiers modifiés, non commités");
});

test("343:C5 a failed check fades the pill and says when and why, in no red", async () => {
  const { find } = await mount(Pill, props({ ...behind, failed: true, checked_at: "2026-11-09T11:48:00Z" }));
  assert.equal(find("[data-test=repository-pill]")!.hasAttribute("data-stale"), true);
  const notice = find("[data-test=repository-failed]")!;
  assert.equal(text(notice), "Dernière vérification échouée il y a 12 min : le dépôt distant n'a pas répondu");
  assert.doesNotMatch(notice.outerHTML, /tone="bad"|data-tone="bad"/);
});

test("343:C2 no gap, no pill; a fresh one is not faded", async () => {
  const { find, set } = await mount(Pill, props(repo()));
  assert.equal(find("[data-test=repository-pill]"), null);
  await set(props(null));
  assert.equal(find("[data-test=repository-pill]"), null);
  await set(props(behind));
  assert.equal(find("[data-test=repository-pill]")!.hasAttribute("data-stale"), false);
});

test("the check and the copy are asked, the command as it came; checking says so", async () => {
  const { find, emitted, set } = await mount(Pill, props(behind));
  (find("[data-test=repository-check]") as HTMLButtonElement).click();
  (find("[data-test=repository-copy]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.check, [[]]);
  assert.deepEqual(emitted.copy, [["git -C /home/me/medicis pull --ff-only"]]);
  await set(props(behind, { checking: true }));
  assert.equal(find("[data-test=repository-check]")!.getAttribute("aria-label"), "vérification…");
});

const aligned = (o: Partial<InstanceAligned> = {}): InstanceAligned => ({
  start: "7afe0e8", end: "a1b2c3d", changed: ["boards/produit.toml"], pin_before: null, pin_after: null, following: "",
  reloaded: { synced: { created: [], updated: [], removed: [] }, boards: [], agents: [], problem: "", applied: [], restart: [] }, invalid: [], left: [], ...o,
} as InstanceAligned);

test("652:C1 behind alone offers to pull, says what a moved pin does, and keeps the command", async () => {
  const { find, emitted } = await mount(Pill, props(behind));
  const button = find("[data-test=repository-pull]") as HTMLButtonElement;
  assert.equal(text(button), "Tirer 1 commit");
  assert.equal(text(find("[data-test=repository-pull-hint]")), "Si l'épingle a changé, Debussy se met à jour et redémarre.");
  assert.equal(text(find("[data-test=repository-command]")), "git -C /home/me/medicis pull --ff-only");
  button.click();
  assert.deepEqual(emitted.pull, [[]]);
});

test("652:C2 both sides offer no button but the command; ahead or up to date, neither", async () => {
  const both = repo({ gap: "both", behind: 3, ahead: 1, incoming, command: "git -C /m pull --rebase" });
  const { find, set } = await mount(Pill, props(both));
  assert.equal(find("[data-test=repository-pull]"), null);
  assert.ok(find("[data-test=repository-command]"));
  for (const r of [repo({ gap: "ahead", ahead: 1 }), repo()]) {
    await set(props(r, { open: true }));
    assert.equal(find("[data-test=repository-pull]"), null);
    assert.equal(find("[data-test=repository-command]"), null);
  }
});

test("while pulling, the button and the check are held, the copy is not", async () => {
  const { find } = await mount(Pill, props(behind, { pulling: true }));
  const held = (name: string) => (find(`[data-test=repository-${name}]`) as HTMLButtonElement).disabled;
  assert.equal(text(find("[data-test=repository-pull]")), "Tirage…");
  assert.deepEqual([held("pull"), held("check"), held("copy")], [true, true, false]);
});

test("the result replaces the list and the button: what changed, then what was taken up", async () => {
  const { find, set } = await mount(Pill, props(repo(), { open: true, pulled: aligned() }));
  assert.equal(text(find("[data-test=repository-result]")), "Dépôt tiré : 1 fichier changéBoards et agents rechargés.");
  assert.equal(find("[data-test=repository-pull]"), null);
  assert.equal(find("[data-test=repository-incoming]"), null);
  assert.equal(find("[data-test=repository-invalid]"), null);
  assert.equal(find("[data-test=repository-restart]"), null);
  await set(props(repo(), { open: true, pulled: aligned({ changed: ["debussy.toml", "uv.lock"], following: "asked", reloaded: null }) }));
  assert.equal(text(find("[data-test=repository-result]")), "Dépôt tiré : 2 fichiers changésMise à jour de Debussy en préparation, puis redémarrage. Les sessions continuent.");
  const restart = [{ setting: "port" }] as unknown as NonNullable<InstanceAligned["reloaded"]>["restart"];
  await set(props(repo(), { open: true, pulled: aligned({ invalid: ["agents/x.toml : illisible"], reloaded: { ...aligned().reloaded!, restart } }) }));
  assert.match(text(find("[data-test=repository-invalid]")), /agents\/x\.toml : illisible/);
  assert.equal(text(find("[data-test=repository-restart]")), "Un redémarrage de Debussy est nécessaire.");
});

test("no gap: the pill stays while its popover is open, and is gone otherwise", async () => {
  const { find, set } = await mount(Pill, props(repo(), { open: true }));
  assert.equal(find("[data-test=repository-pill]")!.getAttribute("data-tone"), "ok");
  assert.equal(find("[data-test=repository-pill]")!.getAttribute("aria-label"), "Dépôt de l'instance : À jour");
  await set(props(repo(), { open: false }));
  assert.equal(find("[data-test=repository-pill]"), null);
});
