import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { stubClipboard } from "../../../../../test/clipboard.ts";
import type { InForceView } from "../../utils/sessions.ts";
import InForce from "./InForce.vue";

const born: InForceView = { kept: true, agent: "lead", run: 1, persona: "Tu t'appelles Alma.\nAlma : un geste économe.", text: "Tu mènes.\nTu livres.", brief: "Le 7.\nVas-y.\nMerci." };
const props = (more: Record<string, unknown> = {}) => ({ inForce: born, voice: { name: "Alma", face: null }, open: true, tab: "persona", started: "2026-11-08T14:02:00Z", unapplied: false, ...more });
const text = (el: Element | null) => (el?.textContent ?? "").replace(/\s+/g, " ").trim();

test("folded, the chip says who, the lines of the instructions and of the brief; the panel is not in the DOM", async () => {
  const { find } = await mount(InForce, props({ open: false }));
  const chip = find("[data-test=inforce-chip]");
  assert.match(text(chip), /Alma.*2.*3/);
  assert.equal(chip?.getAttribute("aria-expanded"), "false");
  assert.equal(find("[data-test=inforce-panel]"), null);
  assert.equal(find("[data-test=inforce-alert]"), null);
});

test("a click on the chip asks to open, and a click on it open asks to close", async () => {
  const closed = await mount(InForce, props({ open: false }));
  (closed.find("[data-test=inforce-chip]") as HTMLButtonElement).click();
  assert.deepEqual(closed.emitted["update:open"], [[true]]);
  const opened = await mount(InForce, props());
  (opened.find("[data-test=inforce-chip]") as HTMLButtonElement).click();
  assert.deepEqual(opened.emitted["update:open"], [[false]]);
});

test("unfolded, the panel is headed by the birth, has three tabs and says since when the persona is in force", async () => {
  const { find, findAll } = await mount(InForce, props());
  assert.match(text(find("[data-test=inforce-head]")), /Ce que reçoit cette session · née le 08\/11 15:02/);
  assert.deepEqual(findAll("[data-test=inforce-tabs] button").map((b) => text(b).replace(/\d+$/, "").trim()), ["Persona", "Instructions", "Brief"]);
  assert.match(text(find("[data-test=inforce-bar]")), /^En vigueur depuis le début de la session\. Une autre persona n'arrive qu'avec une nouvelle session ou une relève\./);
  assert.match(text(find("[data-test=inforce-text]")), /Tu t'appelles Alma\./);
});

test("a tab chosen is asked, and shows the text of its part: instructions then brief", async () => {
  const { find, findAll, emitted, set } = await mount(InForce, props());
  (findAll("[data-test=inforce-tabs] button")[1] as HTMLButtonElement).click();
  assert.deepEqual(emitted["update:tab"], [["instructions"]]);
  await set({ tab: "instructions" });
  assert.equal(find("[data-test=inforce-text]")?.textContent, "Tu mènes.\nTu livres.");
  await set({ tab: "brief" });
  assert.equal(find("[data-test=inforce-text]")?.textContent, "Le 7.\nVas-y.\nMerci.");
  assert.match(text(find("[data-test=inforce-bar]")), /^Envoyé une seule fois, au premier message de cette session\. Une reprise ne le répète pas\.$/);
});

test("the instructions of a mission are said frozen at its birth, and since the run that gave them when it is not the first", async () => {
  const { find, set } = await mount(InForce, props({ tab: "instructions" }));
  assert.equal(text(find("[data-test=inforce-bar]")), "En vigueur depuis le début de la session. Les instructions d'une mission sont figées à sa naissance : un changement du fichier de l'agent n'arrive qu'avec une nouvelle mission.");
  await set({ inForce: { ...born, run: 3 } });
  assert.match(text(find("[data-test=inforce-bar]")), /^En vigueur depuis le run 3\. Les instructions d'une mission sont figées à sa naissance/);
});

test("Copier copies the text of the tab shown", async () => {
  const { find, set } = await mount(InForce, props({ tab: "instructions" }));
  assert.deepEqual(await stubClipboard(() => (find("[data-test=inforce-copy]") as HTMLButtonElement).click()), ["Tu mènes.\nTu livres."]);
  await set({ tab: "persona" });
  assert.deepEqual(await stubClipboard(() => (find("[data-test=inforce-copy]") as HTMLButtonElement).click()), [born.persona]);
  await set({ tab: "brief" });
  assert.deepEqual(await stubClipboard(() => (find("[data-test=inforce-copy]") as HTMLButtonElement).click()), [born.brief]);
});

test("Escape and a click outside ask to close; a click inside does not", async () => {
  const { find, emitted } = await mount(InForce, props());
  (find("[data-test=inforce-panel]") as HTMLElement).click();
  assert.equal(emitted["update:open"], undefined);
  find("[data-test=inforce]")!.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
  assert.deepEqual(emitted["update:open"], [[false]]);
  document.body.click();
  assert.deepEqual(emitted["update:open"], [[false], [false]]);
});

test("the alert shows on the chip and in the panel when the last run was given a text it did not apply", async () => {
  const { find } = await mount(InForce, props({ unapplied: true }));
  assert.ok(find("[data-test=inforce-chip] [data-tone=warn]"));
  assert.match(text(find("[data-test=inforce-alert]")), /Run repris : un autre texte a été donné, la session garde celui de sa naissance\. Il prendra effet à la prochaine relève\./);
});

test("a free session says nothing is injected, is disabled and never opens, even asked to", async () => {
  const { find, emitted } = await mount(InForce, props({ inForce: { ...born, agent: "", persona: "", text: "" } }));
  const chip = find("[data-test=inforce-chip]");
  assert.equal(chip?.getAttribute("aria-disabled"), "true");
  assert.match(text(chip), /rien d'injecté/);
  assert.equal(chip?.getAttribute("title"), "Session libre : Debussy n'injecte ni persona, ni instructions, ni brief");
  assert.equal(find("[data-test=inforce-panel]"), null);
  (chip as HTMLButtonElement).click();
  assert.equal(emitted["update:open"], undefined);
});

test("a bare agent: its chip, its alert, its empty instructions and its absent persona, each with its sentence", async () => {
  const bare = { ...born, persona: "", text: "" };
  const { find, set } = await mount(InForce, props({ inForce: bare, tab: "instructions" }));
  assert.match(text(find("[data-test=inforce-chip]")), /Agent nu/);
  assert.ok(find("[data-test=inforce-chip] [data-tone=warn]"));
  assert.equal(text(find("[data-test=inforce-alert]")), "Mission née sans fichier d'agent : ni instructions ni persona, seulement le brief.");
  assert.equal(text(find("[data-test=inforce-empty]")), "Aucune instruction. Cette mission est née sans fichier d'agent et le restera, même si le template est tiré depuis.");
  assert.equal(find("[data-test=inforce-copy]"), null);
  await set({ tab: "persona" });
  assert.equal(text(find("[data-test=inforce-empty]")), "Pas de persona : cette session est née sans. Une persona n'arrive qu'avec une nouvelle session ou une relève.");
});

test("a persona absent from an agent that has instructions, and an empty brief, say so", async () => {
  const { find, set } = await mount(InForce, props({ inForce: { ...born, persona: "", brief: "" } }));
  assert.match(text(find("[data-test=inforce-empty]")), /^Pas de persona : cette session est née sans\./);
  await set({ tab: "brief" });
  assert.equal(text(find("[data-test=inforce-empty]")), "Pas de brief : le premier message de cette session ne portait rien avant son texte.");
});

test("a session born before the text was kept: « non gardé » on persona and instructions, the brief still readable", async () => {
  const old = { ...born, kept: false, persona: "", text: "" };
  const { find, set } = await mount(InForce, props({ inForce: old }));
  assert.match(text(find("[data-test=inforce-chip]")), /non gardé/);
  const said = "Non gardé : cette session est née avant que Debussy garde ce qu'il donne à ses runs.";
  assert.equal(text(find("[data-test=inforce-empty]")), said);
  await set({ tab: "instructions" });
  assert.equal(text(find("[data-test=inforce-empty]")), said);
  await set({ tab: "brief" });
  assert.equal(find("[data-test=inforce-text]")?.textContent, born.brief);
});

test("there is no « fichier modifié » badge and no link to relieve the handler", async () => {
  const { find } = await mount(InForce, props({ tab: "instructions" }));
  assert.equal(find("a"), null);
  assert.doesNotMatch(text(find("[data-test=inforce]")), /modifié|Relever/);
});
