import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { Waiting } from "../../utils/instance.ts";
import { draftForce, draftState } from "../../utils/draft.ts";
import DraftPill from "./DraftPill.vue";

const NOW = Date.parse("2026-12-04T12:00:00Z");
const URL = "https://github.com/jcbianic/medicis/pull/215";
const out = (o: Record<string, unknown>) => ({ title: "board edit rr0xwy", url: URL, why: "", at: "2026-12-04T11:59:58Z", invalid: [], blockers: [], restart: [], following: "", ...o });
const waiting = (o: Record<string, unknown> = {}) => ({ armed: true, subjects: [], count: 0, asked: false, outcome: null, ...o }) as unknown as Waiting;
const three = ["agent skill update kjm604", "library pull impeccable", "board recruit sep3ey"];
const props = (draft: Waiting | null, o: Record<string, unknown> = {}) => ({ draft, state: draftState(draft, NOW), force: draftForce(draftState(draft, NOW), draft), publishing: false, failure: "", ...o });
const stated = (draft: Waiting | null) => ({ draft, state: draftState(draft, NOW), force: draftForce(draftState(draft, NOW), draft) });
const text = (el: Element | null) => el!.textContent!.replace(/\s+/g, " ").trim();

test("331:C11 one write waiting: « Publier (1) », nothing drawn when nothing waits or no draft is kept", async () => {
  const { find, set } = await mount(DraftPill, props(waiting({ subjects: ["agent skill update kjm604"], count: 1 })));
  const pill = find("[data-test=draft-pill]")!;
  assert.equal(pill.getAttribute("data-state"), "pending");
  assert.equal(text(pill.querySelector(".draft-pill__word")), "Publier");
  assert.equal(text(pill.querySelector(".draft-pill__n")), "1");
  assert.equal(pill.getAttribute("aria-label"), "Publier (1) : 1 geste attend dans le brouillon");
  await set(stated(waiting()));
  assert.equal(find("[data-test=draft-pill]"), null);
  await set(stated(null));
  assert.equal(find("[data-test=draft-pill]"), null);
});

test("331:C11 the popover lists the subjects and the click asks the publication", async () => {
  const { find, findAll, emitted } = await mount(DraftPill, props(waiting({ subjects: three, count: 3 })));
  assert.deepEqual(findAll("[data-test=draft-subject]").map(text), three);
  (find("[data-test=draft-publish]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.publish, [[]]);
  assert.match(text(find("[data-test=draft-publish]")), /Publier \(3\)/);
});

test("331:C11 asked, then in progress: the engine has the hand, no button", async () => {
  const { find, set } = await mount(DraftPill, props(waiting({ subjects: three, count: 3, asked: true })));
  assert.equal(find("[data-test=draft-pill]")!.getAttribute("data-state"), "asked");
  assert.equal(find("[data-test=draft-publish]"), null);
  await set(stated(waiting({ subjects: three, count: 3, outcome: out({ state: "publishing" }) })));
  assert.equal(find("[data-test=draft-pill]")!.getAttribute("data-state"), "publishing");
  assert.equal(find(".draft-pill__word"), null, "the engine at work says no word");
  assert.equal(find("[data-test=draft-publish]"), null);
});

test("331:C11 published: the pull request, and what the alignment says (invalid files, restart)", async () => {
  const { find, findAll } = await mount(DraftPill, props(waiting({ outcome: out({ state: "published", invalid: ["boards/rr0xwy.toml : champ inconnu"], restart: [{ field: "gateway.port", running: "8710", defined: "8720", reconfigured: false, running_off: [], defined_off: [] }] }) })));
  const pill = find("[data-test=draft-pill]")!;
  assert.equal(pill.getAttribute("data-state"), "published");
  assert.match(text(pill), /#215/);
  const pr = find("[data-test=draft-pr]")!;
  assert.equal(pr.getAttribute("href"), URL);
  assert.match(text(pr), /^#215\s*board edit rr0xwy/);
  assert.deepEqual(findAll("[data-test=draft-invalid]").map(text), ["boards/rr0xwy.toml : champ inconnu"]);
  assert.deepEqual(findAll("[data-test=draft-restart]").map(text), ["gateway.port : 8710 → 8720"]);
});

const UNREACHABLE = "L'Instance Steward n'a pas pu être appelé : Debussy est en pause.";

test("331:C11 conflict: the draft is kept, the steward is at it, its pull request is linked, and one can publish again", async () => {
  const { find, emitted } = await mount(DraftPill, props(waiting({ subjects: ["board edit rr0xwy"], count: 1, outcome: out({ state: "conflict", title: "" }) })));
  assert.equal(find("[data-test=draft-pill]")!.getAttribute("data-state"), "conflict");
  assert.equal(find("[data-test=draft-pr]")!.getAttribute("href"), URL);
  assert.equal(text(find("[data-test=draft-pr]")), "#215");
  assert.equal(find(".draft-pop__title"), null, "no title to say, none drawn");
  assert.equal(find("[data-test=draft-why]"), null);
  assert.equal(text(find(".draft-pop__hint")), "Rien n'est perdu. L'Instance Steward résout le conflit et vous dit quand republier.");
  assert.match(text(find("[data-test=draft-publish]")), /Republier \(1\)/);
  (find("[data-test=draft-publish]") as HTMLButtonElement).click();
  assert.equal(emitted.publish?.length, 1);
});

test("662:C5 the steward could not be called: the reason is told, and publishing again calls it again", async () => {
  const { find } = await mount(DraftPill, props(waiting({ subjects: ["x"], count: 1, outcome: out({ state: "conflict", why: UNREACHABLE }) })));
  assert.equal(text(find("[data-test=draft-pill] .draft-pill__word")), "Conflit");
  assert.equal(text(find("[data-test=draft-why]")), UNREACHABLE);
  assert.equal(text(find(".draft-pop__hint")), "Rien n'est perdu. Republier appelle à nouveau l'Instance Steward.");
});

test("331:C11 failed and merged-but-not-aligned each say their own thing", async () => {
  const { find, findAll, set } = await mount(DraftPill, props(waiting({ subjects: ["x"], count: 1, outcome: out({ state: "failed", why: "GitHub ne répond pas", url: "" }) })));
  assert.equal(find("[data-test=draft-pill]")!.getAttribute("data-state"), "failed");
  assert.match(text(find("[data-test=draft-publish]")), /Réessayer \(1\)/);
  await set(stated(waiting({ outcome: out({ state: "align_refused", why: "La racine n'est pas propre.", blockers: ["fichier suivi modifié : agents/kjm604.toml"] }) })));
  assert.equal(find("[data-test=draft-pill]")!.getAttribute("data-state"), "align_refused");
  assert.equal(find("[data-test=draft-publish]"), null);
  assert.equal(text(find("[data-test=draft-pr]")).startsWith("#215"), true);
  assert.deepEqual(findAll("[data-test=draft-blocker]").map(text), ["fichier suivi modifié : agents/kjm604.toml"]);
});

test("331:C11 an ask refused says why", async () => {
  const { find } = await mount(DraftPill, props(waiting({ subjects: ["x"], count: 1 }), { failure: "le brouillon est vide" }));
  assert.equal(text(find("[data-test=draft-failure]")), "le brouillon est vide");
});

test("414:C7 a publication with an alert says it in its name", async () => {
  const late = new Date(NOW - 60000).toISOString();
  const { find } = await mount(DraftPill, props(waiting({ outcome: out({ state: "published", at: late, invalid: ["boards/x.toml"], restart: [{ field: "gateway.port", running: "8710", defined: "8720", reconfigured: false, running_off: [], defined_off: [] }] }) })));
  assert.equal(find("[data-test=draft-pill]")!.getAttribute("aria-label"), "Publié : PR #215, à vérifier : 1 invalide, 1 au redémarrage");
});

const pillOf = async (draft: Waiting) => (await mount(DraftPill, props(draft))).find("[data-test=draft-pill]")!;

test("414:C1 Publier and Échec are full, with their word and the gestures waiting", async () => {
  const pending = await pillOf(waiting({ subjects: three, count: 3 }));
  assert.equal(pending.getAttribute("data-force"), "act");
  assert.equal(text(pending.querySelector(".draft-pill__word")), "Publier");
  assert.equal(text(pending.querySelector(".draft-pill__n")), "3");
  const failed = await pillOf(waiting({ subjects: ["x"], count: 1, outcome: out({ state: "failed", why: "non", url: "" }) }));
  assert.equal(failed.getAttribute("data-force"), "act");
  assert.equal(text(failed.querySelector(".draft-pill__word")), "Échec");
  assert.equal(text(failed.querySelector(".draft-pill__n")), "1");
});

test("414:C2 Conflit and Pas alignée are tinted and say their word; a publication with an alert is tinted, without a word", async () => {
  const conflict = await pillOf(waiting({ subjects: ["x"], count: 1, outcome: out({ state: "conflict", why: "non", url: "" }) }));
  assert.equal(conflict.getAttribute("data-force"), "watch");
  assert.equal(text(conflict.querySelector(".draft-pill__word")), "Conflit");
  const unaligned = await pillOf(waiting({ outcome: out({ state: "align_refused", blockers: ["a", "b"] }) }));
  assert.equal(unaligned.getAttribute("data-force"), "watch");
  assert.equal(text(unaligned.querySelector(".draft-pill__word")), "Pas alignée");
  const alerted = await pillOf(waiting({ outcome: out({ state: "published", at: new Date(NOW - 60000).toISOString(), invalid: ["x"] }) }));
  assert.equal(alerted.getAttribute("data-force"), "watch");
  assert.equal(alerted.querySelector(".draft-pill__word"), null);
});

test("414:C3 asked, in progress and published without an alert draw no word", async () => {
  for (const w of [waiting({ subjects: ["x"], count: 1, asked: true }), waiting({ subjects: ["x"], count: 1, outcome: out({ state: "publishing" }) }), waiting({ outcome: out({ state: "published" }) })]) {
    const pill = await pillOf(w);
    assert.equal(pill.getAttribute("data-force"), "wait");
    assert.equal(pill.querySelector(".draft-pill__word"), null);
  }
});

test("414:C5 the round case counts gestures only: none on a publication or a merge not aligned, whose counts are mentions with their icon", async () => {
  const published = await pillOf(waiting({ outcome: out({ state: "published", invalid: ["x"], restart: [{ field: "a.b", running: "1", defined: "2", reconfigured: false, running_off: [], defined_off: [] }] }) }));
  assert.equal(published.querySelector(".draft-pill__n"), null);
  assert.equal(published.querySelectorAll(".draft-pill__chip").length, 2);
  const merged = await pillOf(waiting({ outcome: out({ state: "align_refused", blockers: ["a", "b"] }) }));
  assert.equal(merged.querySelector(".draft-pill__n"), null);
  assert.equal(text(merged.querySelector(".draft-pill__chip")), "2");
  assert.doesNotMatch(text(merged), /#/, "no PR mention on a merge not aligned");
  const noUrl = await pillOf(waiting({ outcome: out({ state: "published", url: "" }) }));
  assert.doesNotMatch(text(noUrl), /#/, "no « # » alone when the publication has no PR");
});

test("414:C8 a click on the full pill asks no publication", async () => {
  const { find, emitted } = await mount(DraftPill, props(waiting({ subjects: three, count: 3 })));
  (find("[data-test=draft-pill]") as HTMLButtonElement).click();
  assert.equal(emitted.publish, undefined);
});

const everyState = () => [
  waiting({ subjects: three, count: 3 }),
  waiting({ subjects: three, count: 3, asked: true }),
  waiting({ subjects: three, count: 3, outcome: out({ state: "publishing" }) }),
  waiting({ outcome: out({ state: "published" }) }),
  waiting({ outcome: out({ state: "published", at: new Date(NOW - 60000).toISOString(), invalid: ["x"] }) }),
  waiting({ subjects: ["x"], count: 1, outcome: out({ state: "conflict", why: "L'Instance Steward n'a pas pu être appelé : Debussy est en pause." }) }),
  waiting({ subjects: ["x"], count: 1, outcome: out({ state: "failed", why: "GitHub ne répond pas", url: "" }) }),
  waiting({ outcome: out({ state: "align_refused", why: "la racine ne peut pas être alignée : …", blockers: ["la racine est sur la branche x, pas sur main", "la racine a 2 commit(s) que le distant n'a pas", "fichier suivi modifié : a"] }) }),
];

test("414:C9 the window repeats nothing of the pill: its head is its icon and its title, no progress bar", async () => {
  for (const w of everyState()) {
    const { find } = await mount(DraftPill, props(w));
    const head = find(".draft-pop__head")!;
    assert.equal(head.querySelectorAll("b").length, 1);
    assert.equal(head.children.length, 2, "an icon and a title");
    assert.equal(find("[role=progressbar]"), null);
    assert.equal(find(".draft-pop__bar"), null);
  }
});

test("414:C9 the window says no Git word without its meaning", async () => {
  for (const w of everyState()) {
    const { find } = await mount(DraftPill, props(w));
    const said = text(find("[data-test=draft-pop]"));
    assert.doesNotMatch(said, /branche par défaut/i, "the whole rendered text, the engine's reason included");
    if (/racine/i.test(said)) assert.match(said, /La racine est le dossier de l'instance/, "the root is said once, in plain words");
  }
});

test("414 the pill's name says no « # » alone without a pull request, and the count agrees in number", async () => {
  const none = await pillOf(waiting({ outcome: out({ state: "published", url: "" }) }));
  assert.doesNotMatch(none.getAttribute("aria-label")!, /#/);
  const late = new Date(NOW - 60000).toISOString();
  const one = await pillOf(waiting({ outcome: out({ state: "published", at: late, invalid: ["x"] }) }));
  assert.match(one.getAttribute("aria-label")!, /1 invalide,/);
  const two = await pillOf(waiting({ outcome: out({ state: "published", at: late, invalid: ["x", "y"] }) }));
  assert.match(two.getAttribute("aria-label")!, /2 invalides,/);
});

test("414:C9 a merge not aligned with no cause listed keeps its reason, with no empty list, no « 0 » and no « ci-dessus »", async () => {
  const { find, findAll } = await mount(DraftPill, props(waiting({ outcome: out({ state: "align_refused", why: "le distant ne répond pas : la racine reste où elle est", blockers: [] }) })));
  assert.equal(findAll("[data-test=draft-blocker]").length, 0);
  assert.equal(find(".draft-pop__list"), null, "no empty list");
  assert.equal(find(".draft-pill__chip"), null, "no « 0 » case");
  assert.match(text(find("[data-test=draft-why]")), /le distant ne répond pas/);
  assert.doesNotMatch(text(find("[data-test=draft-pop]")), /ci-dessus/);
});

test("567:C1 a refused publication opens the popover again on the refusal", async () => {
  const { find, set } = await mount(DraftPill, props(waiting({ subjects: three, count: 3 })));
  const pop = find("[data-popover]")!;
  (find("[data-test=draft-publish]") as HTMLButtonElement).click();
  await Promise.resolve();
  assert.equal(pop.hasAttribute("data-open"), false);
  await set({ failure: "rien ne prend les demandes" });
  assert.equal(pop.hasAttribute("data-open"), true);
  assert.equal(text(find("[data-test=draft-failure]")), "rien ne prend les demandes");
});
