import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { Waiting } from "../../utils/instance.ts";
import { draftState } from "../../utils/draft.ts";
import DraftPill from "./DraftPill.vue";

const NOW = Date.parse("2026-12-04T12:00:00Z");
const URL = "https://github.com/jcbianic/medicis/pull/215";
const out = (o: Record<string, unknown>) => ({ title: "board edit rr0xwy", url: URL, why: "", at: "2026-12-04T11:59:58Z", invalid: [], blockers: [], restart: [], following: "", ...o });
const waiting = (o: Record<string, unknown> = {}) => ({ armed: true, subjects: [], count: 0, asked: false, outcome: null, ...o }) as unknown as Waiting;
const three = ["agent skill update kjm604", "library pull impeccable", "board recruit sep3ey"];
const props = (draft: Waiting | null, o: Record<string, unknown> = {}) => ({ draft, state: draftState(draft, NOW), publishing: false, failure: "", ...o });
const stated = (draft: Waiting | null) => ({ draft, state: draftState(draft, NOW) });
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
  assert.equal(text(find(".draft-pill__word")), "Publication");
  assert.ok(find("[role=progressbar]"));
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

test("331:C11 conflict: the draft is kept, the reason is told, and one can publish again", async () => {
  const { find, emitted } = await mount(DraftPill, props(waiting({ subjects: ["board edit rr0xwy"], count: 1, outcome: out({ state: "conflict", why: "la branche a changé boards/rr0xwy.toml", url: "", title: "" }) })));
  assert.equal(find("[data-test=draft-pill]")!.getAttribute("data-state"), "conflict");
  assert.match(text(find("[data-test=draft-why]")), /la branche a changé boards\/rr0xwy\.toml/);
  assert.match(text(find("[data-test=draft-publish]")), /Republier \(1\)/);
  (find("[data-test=draft-publish]") as HTMLButtonElement).click();
  assert.equal(emitted.publish?.length, 1);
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
  assert.equal(find("[data-test=draft-pill]")!.getAttribute("aria-label"), "Publié : PR #215, à vérifier : 1 invalides, 1 au redémarrage");
});
