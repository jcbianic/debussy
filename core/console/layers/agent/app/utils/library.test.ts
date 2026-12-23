import { test } from "node:test";
import assert from "node:assert/strict";
import { agentsOffered, updateMatch, avatarMatch, personaMatch, templateMatch, avatarImage, avatarLabel, avatarsTally, personasTally, templatesTally, updatesTally, upgradeNames, avatarsOffered, avatarUpdates, libraryRedirect, personaFace, personaUpdates, personasOffered, screenBlocked, screenPins, sourceKinds, toSourceRequest, type AgentPreview, type AvatarView, type TemplateView } from "./library.ts";
import type { SkillSource } from "./agentSkills.ts";
import type { PersonaView } from "./assignments.ts";
import { tongueOf } from "../../../../test/i18n.ts";
const FR_TONGUE = tongueOf("fr");

const persona = (more: Partial<PersonaView>) => ({ word: "farrenc", name: "Farrenc", face: "avatars/farrenc.png", avatar: "farrenc.png", personality: "", agent: "", agent_name: "", state: "pulled", source: "acme/s", version: "aaaaaaa", update: "", ...more }) as PersonaView;
const source = (more: Partial<SkillSource>) => ({ source: "acme/skills", commit: "abc1234", offers: {}, problem: "", ...more }) as SkillSource;

test("a source is trimmed", () => {
  assert.equal(toSourceRequest("  acme/skills \n"), "acme/skills");
});

test("the columns of the sources are the kinds beyond skills that one of them offers, each headed by its plural noun, none offered at zero", () => {
  const some = [source({ offers: { skill: 12, avatar: 2, agent: 1 } }), source({ source: "./mine", offers: { skill: 0, avatar: 0, persona: 3 } })];
  assert.deepEqual(sourceKinds(some, FR_TONGUE), [{ kind: "avatar", label: "avatars" }, { kind: "agent", label: "agents" }, { kind: "persona", label: "personas" }]);
  assert.deepEqual(sourceKinds([source({})], FR_TONGUE), []);
});

test("a kind of another layer is headed by the message its page declares, and one no page declares has no column: no raw word", () => {
  const units = { ticket: (n: number) => `${n} ticket${n > 1 ? "s" : ""}`, palette: (n: number) => `${n} palette${n > 1 ? "s" : ""}` };
  const columns = sourceKinds([source({ offers: { skill: 4, ticket: 1, palette: 2, lot: 3 } })], FR_TONGUE, units);
  assert.deepEqual(columns, [{ kind: "ticket", label: "tickets" }, { kind: "palette", label: "palettes" }]);
  assert.deepEqual(sourceKinds([source({ offers: { ticket: 1, lot: 3 } })], FR_TONGUE), []);
});

test("the avatars pulled whose source holds another image are the updates' own", () => {
  const portrait = (name: string, update = "") => ({ name, source: "acme/s", state: "pulled", version: "aaaaaaa", update }) as AvatarView;
  assert.deepEqual(avatarUpdates([portrait("a.png", "bbbbbbb"), portrait("b.png")]).map((a) => a.name), ["a.png"]);
});

test("every old address of the Library leads to its view, the rest of the query and the hash kept", () => {
  assert.deepEqual(libraryRedirect({}, {}, ""), { path: "/library/skills", query: {}, hash: "" });
  assert.deepEqual(libraryRedirect({}, { kind: "avatars" }, ""), { path: "/library/avatars", query: {}, hash: "" });
  assert.deepEqual(libraryRedirect({}, { kind: "agents", q: "x" }, "#h"), { path: "/library/agents", query: { q: "x" }, hash: "#h" });
  assert.deepEqual(libraryRedirect({}, { kind: "personas", source: "a/b", x: "1" }, ""), { path: "/library/personas", query: { source: "a/b", x: "1" }, hash: "" });
  assert.deepEqual(libraryRedirect({}, { kind: "odd" }, ""), { path: "/library/skills", query: {}, hash: "" });
  assert.deepEqual(libraryRedirect({}, { tab: "sources" }, ""), { path: "/library/sources", query: {}, hash: "" });
  assert.deepEqual(libraryRedirect({}, { tab: "updates", x: "1" }, "#h"), { path: "/library/updates", query: { x: "1" }, hash: "#h" });
  assert.deepEqual(libraryRedirect({}, { tab: "libraries" }, ""), { path: "/library/sources", query: {}, hash: "" });
  assert.deepEqual(libraryRedirect({ name: "a b" }, { x: "1" }, ""), { path: "/library/skills/a%20b", query: { x: "1" }, hash: "" });
});

const avatar = (more: Partial<AvatarView>) => ({ name: "bach.png", source: "acme/s", state: "offered", version: "", update: "", ...more }) as AvatarView;

test("an avatar's image is the instance's once pulled, the source's while offered; the box lists what the plugged source offers", () => {
  assert.equal(avatarImage(avatar({ state: "pulled" })), "/api/avatars/bach.png");
  assert.equal(avatarImage(avatar({ name: "a b.png" })), "/api/avatars/a%20b.png/upstream");
  const all = [avatar({ name: "a.png" }), avatar({ name: "b.png", source: "other/s" }), avatar({ name: "c.png", state: "pulled" })];
  assert.deepEqual(avatarsOffered(all, "acme/s").map((a) => a.name), ["a.png"]);
});

const template = (more: Partial<TemplateView>) => ({ id: "ravel", state: "to_pull", agent: "", source: "acme/s", update: "", ...more }) as TemplateView;

test("the catalogue of agents holds the templates of the sources, not the package's; the box lists what the plugged source offers", () => {
  const all = [template({}), template({ id: "hr", source: "" }), template({ id: "liszt", source: "other/s" })];
  assert.deepEqual(agentsOffered(all).map((t) => t.id), ["ravel", "liszt"]);
  assert.deepEqual(agentsOffered(all, "acme/s").map((t) => t.id), ["ravel"]);
});

test("a screen with a command the CLI lacks blocks the pull; one whose commands all exist does not", () => {
  const screen = (...wrong: string[]) => ({ commands: wrong.map((w) => ({ wrong: w })) }) as AgentPreview;
  assert.equal(screenBlocked(screen("", "")), false);
  assert.equal(screenBlocked(screen("", "no command `debussy x`")), true);
  assert.equal(screenBlocked(screen()), false);
});

test("the screen's pins are the skills shown to pin, at the version shown, and no other", () => {
  const needed = [
    { name: "tdd", state: "to_pin", source: "acme/s", version: "abc1234", sources: [] },
    { name: "pr", state: "here", source: "", version: "", sources: [] },
    { name: "ci", state: "unknown", source: "", version: "", sources: [] },
  ];
  assert.deepEqual(screenPins({ skills_needed: needed }), { tdd: "abc1234" });
  assert.deepEqual(screenPins({ skills_needed: [] }), {});
});

test("a persona's face is its avatar, the instance's once it has it, the source's while offered; none without a face; the box lists what the source offers", () => {
  assert.equal(personaFace(persona({})), "/api/avatars/farrenc.png");
  assert.equal(personaFace(persona({ state: "offered" })), "/api/avatars/farrenc.png/upstream");
  assert.equal(personaFace(persona({ face: "", avatar: "" })), "");
  assert.equal(personaFace(persona({ face: "avatars/musiciens/clara.png", avatar: "clara.png" })), "/api/avatars/clara.png", "the name the instance keeps it under, never the source's folder");
  const all = [persona({ word: "a", state: "offered" }), persona({ word: "b", state: "offered", source: "other/s" }), persona({ word: "c" })];
  assert.deepEqual(personasOffered(all, "acme/s").map((p) => p.word), ["a"]);
  assert.deepEqual(personaUpdates([persona({ update: "x" }), persona({}), persona({ state: "offered", update: "y" })]).length, 1);
});

test("each view tallies what it holds by source: the agents are the sources' templates alone, the updates what moved", () => {
  const t = (id: string, source: string) => ({ id, source }) as TemplateView;
  assert.deepEqual(avatarsTally([{ source: "a" }, { source: "a" }, { source: "b" }] as AvatarView[]), { a: 2, b: 1 });
  assert.deepEqual(templatesTally([t("hr", ""), t("ravel", "a"), t("bach", "a")]), { a: 2 });
  assert.deepEqual(personasTally([{ source: "a" }] as PersonaView[]), { a: 1 });
  assert.deepEqual(updatesTally([{ name: "s", source: "a" }], [{ name: "f.png", source: "b" }], [{ name: "P", source: "a" }]), { a: 2, b: 1 });
});

test("an avatar, a template and a persona show under the source chosen alone, and the tally of each view says as many", () => {
  const avatars = [{ name: "a.png", source: "x/s" }, { name: "b.png", source: "y/t" }] as AvatarView[];
  const templates = [{ id: "hr", state: "to_pull", source: "x/s" }, { id: "ravel", state: "to_pull", source: "y/t" }, { id: "own", state: "to_pull", source: "" }] as TemplateView[];
  const personas = [{ word: "farrenc", source: "x/s" }, { word: "own", source: "" }] as PersonaView[];
  for (const source of ["x/s", "y/t", "z/u"]) {
    assert.equal(avatarsTally(avatars)[source] ?? 0, avatars.filter((a) => avatarMatch(a, { source })).length);
    assert.equal(templatesTally(templates)[source] ?? 0, agentsOffered(templates.filter((t) => templateMatch(t, { source }))).length);
    assert.equal(personasTally(personas)[source] ?? 0, personas.filter((p) => personaMatch(p, { source })).length);
  }
});

test("an avatar, a template and a persona answer a term in their own fields, and the tally of each view says as many", () => {
  const avatars = [{ name: "farrenc-portrait.png", collection: "portraits", source: "x/s" }, { name: "b.png", collection: "", source: "y/t" }] as AvatarView[];
  const templates = [{ id: "hr", agent: "Ressources", state: "to_pull", source: "x/s" }, { id: "ravel", agent: "", state: "to_pull", source: "y/t" }, { id: "own", agent: "", state: "to_pull", source: "" }] as TemplateView[];
  const personas = [persona({ word: "farrenc", name: "Farrenc", personality: "intraitable sur la justesse", source: "x/s" }), persona({ word: "bach", name: "Bach", personality: "", source: "y/t" })];
  assert.deepEqual(personasTally(personas, "JUSTESSE"), { "x/s": 1 });
  assert.equal(personaMatch(personas[0]!, { source: "", q: "farrenc" }), true, "its word");
  assert.equal(personaMatch(personas[1]!, { source: "", q: "justesse" }), false);
  assert.deepEqual(avatarsTally(avatars, "portraits"), { "x/s": 1 }, "its collection");
  assert.deepEqual(avatarsTally(avatars, "B.PNG"), { "y/t": 1 });
  assert.deepEqual(templatesTally(templates, "ressources"), { "x/s": 1 }, "its agent's name");
  assert.deepEqual(templatesTally(templates, "own"), {}, "the package's templates are not the Library's, a term does not bring them in");
  for (const q of ["", "justesse", "portraits", "ravel", "zzz"]) for (const source of ["x/s", "y/t", "z/u"]) {
    const filter = { source, q };
    assert.equal(avatarsTally(avatars, q)[source] ?? 0, avatars.filter((a) => avatarMatch(a, filter)).length);
    assert.equal(templatesTally(templates, q)[source] ?? 0, agentsOffered(templates.filter((t) => templateMatch(t, filter))).length);
    assert.equal(personasTally(personas, q)[source] ?? 0, personas.filter((p) => personaMatch(p, filter)).length);
  }
});

test("an element with an update shows under the source chosen and the term in its name, as the tally says", () => {
  const items = [{ name: "tdd", source: "a" }, { name: "Farrenc", source: "b" }];
  for (const q of ["", "farrenc", "zzz"]) for (const source of ["a", "b"])
    assert.equal(updatesTally(items, [], [], q)[source] ?? 0, items.filter((i) => updateMatch(i, { source, q })).length);
});

test("the updates answer a term by the name of the element", () => {
  const tally = (q: string) => updatesTally([{ name: "tdd", source: "a" }], [{ name: "farrenc.png", source: "b" }], [{ name: "Farrenc", source: "a" }], q);
  assert.deepEqual(tally("farrenc"), { a: 1, b: 1 });
  assert.deepEqual(tally("tdd"), { a: 1 });
  assert.deepEqual(tally("zzz"), {});
});

test("an avatar is read as a name: without its folder nor its extension, its words apart and capitalised", () => {
  assert.equal(avatarLabel("bach.png"), "Bach");
  assert.equal(avatarLabel("avatars/berthe-morisot.png"), "Berthe Morisot");
  assert.equal(avatarLabel("composers/chopin.png"), "Chopin");
  assert.equal(avatarLabel("robot.v2.jpg"), "Robot.v2");
  assert.equal(avatarLabel("noext"), "Noext");
});

test("« update all » sends none when nothing narrows the views (the server takes none for all), the names shown when they are narrowed", () => {
  const shown = [{ name: "tdd" }, { name: "review" }];
  assert.deepEqual(upgradeNames(shown, false), []);
  assert.deepEqual(upgradeNames(shown, true), ["tdd", "review"]);
  assert.deepEqual(upgradeNames([], true), [], "nothing shown: nothing to send");
});
