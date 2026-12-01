import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { SkillSource } from "../../utils/agentSkills.ts";
import LibrarySources from "./LibrarySources.vue";

const sources = [
  { source: "acme/skills", commit: "abc1234", available: 12, pulled: 3, adopted: 2, used: 1, offers: { skill: 12, avatar: 2, agent: 1 }, path: "/rt/acme", problem: "" },
  { source: "./mine", commit: "", available: null, pulled: 1, adopted: 0, used: null, offers: { skill: 0, avatar: 0, agent: 0 }, path: "./mine", problem: "un dossier n'est plus une bibliothèque" },
] as SkillSource[];

const cells = (row: Element) => [...row.querySelectorAll("td")].map((c) => c.textContent!.trim());

test("the table is headed once: version, one column a kind offered, the funnel; each source is a row of figures in those columns", async () => {
  const { find, findAll } = await mount(LibrarySources, { sources });
  assert.equal(findAll("thead").length, 1);
  assert.deepEqual([...findAll("thead th")].map((h) => h.textContent!.trim()), ["Sources", "Version", "avatars", "agents", "Disponibles", "Tirés", "Adoptés", "Utilisés", "Débrancher"]);
  const [acme, folder] = findAll("[data-test=library-source]");
  assert.deepEqual(cells(acme!).slice(0, -1), ["@abc1234", "2", "1", "12", "3", "2", "1"]);
  assert.deepEqual(cells(folder!).slice(0, -1), ["—", "—", "—", "—", "1", "0", "—"]);
  assert.equal(find("[data-test=library-sources]")!.textContent!.match(/Disponibles/g)!.length, 1);
});

test("the name of a source is written once, and a source at fault says why under it", async () => {
  const { findAll } = await mount(LibrarySources, { sources });
  const [acme, folder] = findAll("[data-test=library-source]");
  assert.equal(acme!.textContent!.match(/acme\/skills/g)!.length, 1);
  assert.equal(folder!.textContent!.match(/\.\/mine/g)!.length, 1);
  assert.match(folder!.textContent!, /un dossier n'est plus une bibliothèque/);
  assert.ok(folder!.querySelector(".agent-error"));
});

test("the help is running text, not a banner, and a source is unplugged from its row", async () => {
  const { find, findAll, emitted } = await mount(LibrarySources, { sources });
  const help = find(".sources-help")!;
  assert.equal(help.tagName, "P");
  assert.match(help.textContent!, /Brancher une source ne donne rien aux agents/);
  assert.equal(find("[data-test=library-sources] .notice"), null);
  (findAll("[data-test=library-source]")[1]!.querySelector("[data-test=skills-unplug]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.unplug, [["./mine"]]);
});

test("no source says so", async () => {
  const { find } = await mount(LibrarySources, { sources: [] });
  assert.match(find("[data-test=library-sources]")!.textContent!, /Aucune source branchée/);
});

test("« Utilisés » says it is being read, without touching the other figures", async () => {
  const { findAll } = await mount(LibrarySources, { sources, reading: true });
  const [acme, folder] = findAll("[data-test=library-source]");
  const used = (row: Element) => row.querySelectorAll("[data-test=skills-figure]")[3]!.textContent;
  assert.equal(used(acme!), "1"); // a figure already read stays
  assert.equal(used(folder!), "…");
  assert.equal(folder!.querySelectorAll("[data-test=skills-figure]")[2]!.textContent, "0");
});

test("a click on the name of a source asks to filter by it", async () => {
  const { findAll, emitted } = await mount(LibrarySources, { sources });
  const by = findAll("[data-test=library-by]");
  assert.ok(by.length, "the name of a source is a button");
  by[0]!.dispatchEvent(new Event("click", { bubbles: true }));
  assert.deepEqual(emitted.source, [["acme/skills"]]);
});

// Reading one source again, from its row (card 285): the page keeps the state (useLibrary), the row only draws it.
const versioned = sources[0]!;
const rereadButton = (row: Element) => row.querySelector("[data-test=sources-reread]") as HTMLButtonElement | null;

test("a source with a version has its ↻ always drawn, named; a folder has none", async () => {
  const { findAll } = await mount(LibrarySources, { sources });
  const [acme, folder] = findAll("[data-test=library-source]");
  const b = rereadButton(acme!)!;
  assert.equal(b.getAttribute("title"), "Relire");
  assert.equal(b.getAttribute("aria-label"), "Relire acme/skills");
  assert.equal(b.dataset.state, "idle");
  assert.equal(rereadButton(folder!), null);
});

test("a click on ↻ asks for that source; the page being busy greys them all; only the row being read says it", async () => {
  const two = [versioned, { ...versioned, source: "acme/t" }] as SkillSource[];
  const { findAll, emitted, set } = await mount(LibrarySources, { sources: two, busy: false });
  rereadButton(findAll("[data-test=library-source]")[1]!)!.click();
  assert.deepEqual(emitted.refresh, [["acme/t"]]);
  await set({ busy: true });
  assert.ok(findAll("[data-test=sources-reread]").every((b) => (b as HTMLButtonElement).disabled));
  await set({ busy: false, rereads: { "acme/skills": { phase: "reading" } } });
  const [a, t] = findAll("[data-test=library-source]").map(rereadButton);
  assert.equal(a!.dataset.state, "reading");
  assert.equal(a!.getAttribute("aria-busy"), "true");
  assert.match(a!.textContent!, /…/);
  assert.equal(t!.dataset.state, "idle");
  assert.equal(t!.textContent!.trim(), "");
});

test("current says so, a move says from which version to which, a failure says why under the name and a click tries again", async () => {
  const { findAll, emitted, set } = await mount(LibrarySources, { sources, rereads: { "acme/skills": { phase: "current" } } });
  const row = () => findAll("[data-test=library-source]")[0]!;
  assert.equal(rereadButton(row())!.dataset.state, "current");
  await set({ rereads: { "acme/skills": { from: "def5678" } } });
  assert.equal(cells(row())[0], "@def5678@abc1234");   // the arrow between them is an icon
  await set({ rereads: { "acme/skills": { phase: "failed", why: "repository not found" } } });
  assert.equal(rereadButton(row())!.dataset.state, "failed");
  assert.match(row().querySelector(".agent-error")!.textContent!, /Relecture impossible : repository not found/);
  rereadButton(row())!.click();
  assert.deepEqual(emitted.refresh, [["acme/skills"]]);
});

test("a source with updates carries ↑N, a link to the updates filtered on it; none at zero", async () => {
  const two = [versioned, { ...versioned, source: "acme/t" }] as SkillSource[];
  const { findAll } = await mount(LibrarySources, { sources: two, updates: { "acme/skills": 3, "acme/t": 0 } });
  const [a, t] = findAll("[data-test=library-source]");
  const pill = a!.querySelector("[data-test=sources-updates]")!;
  assert.match(pill.textContent!, /3/);
  assert.equal(pill.getAttribute("href") ?? pill.getAttribute("to"), "/library/updates?source=acme%2Fskills");
  assert.equal(t!.querySelector("[data-test=sources-updates]"), null);
});

test("the outcomes are said in a polite live region", async () => {
  const { find, set } = await mount(LibrarySources, { sources, updates: { "acme/skills": 3 } });
  const live = find("[data-test=sources-live]")!;
  assert.equal(live.getAttribute("aria-live"), "polite");
  assert.ok(live.classList.contains("sr-only"));
  await set({ said: [{ source: "acme/skills", outcome: "current" }] });
  assert.equal(live.textContent!.trim(), "acme/skills : à jour");
  await set({ said: [{ source: "acme/skills", outcome: "moved" }] });
  assert.equal(live.textContent!.trim(), "acme/skills : 3 mises à jour");
  await set({ said: [{ source: "acme/skills", outcome: "failed", why: "refusé" }] });
  assert.equal(live.textContent!.trim(), "acme/skills : relecture impossible, refusé");
});
