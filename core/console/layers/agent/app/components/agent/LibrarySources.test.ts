import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { SkillSource } from "../../utils/agentSkills.ts";
import LibrarySources from "./LibrarySources.vue";

const sources = [
  { source: "acme/skills", commit: "abc1234", read_at: new Date(Date.now() - 2 * 3_600_000).toISOString(), available: 12, pulled: 3, adopted: 2, used: 1, offers: { skill: 12, avatar: 2, agent: 1 }, path: "/rt/acme", problem: "" },
  { source: "./mine", commit: "", available: null, pulled: 1, adopted: 0, used: null, offers: { skill: 0, avatar: 0, agent: 0 }, path: "./mine", problem: "un dossier n'est plus une bibliothèque" },
] as SkillSource[];

const cells = (row: Element) => [...row.querySelectorAll("td")].map((c) => c.textContent!.trim());

test("the table is headed once: version, one column a kind offered, the funnel; each source is a row of figures in those columns", async () => {
  const { find, findAll } = await mount(LibrarySources, { sources });
  assert.equal(findAll("thead").length, 1);
  assert.deepEqual([...findAll("thead th")].map((h) => h.textContent!.trim()), ["Sources", "Version", "Lue", "avatars", "agents", "Disponibles", "Tirés", "Adoptés", "Utilisés", "Débrancher"]);
  const [acme, folder] = findAll("[data-test=library-source]");
  assert.deepEqual(cells(acme!).slice(0, -1), ["@abc1234", "il y a 2 h", "2", "1", "12", "3", "2", "1"]);
  assert.deepEqual(cells(folder!).slice(0, -1), ["—", "—", "—", "—", "—", "1", "0", "—"]);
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
