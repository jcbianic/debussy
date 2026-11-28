import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, settle, shallowRef, startEach } from "../../../../test/composable.ts";
import type { LibrarySkill, SkillSource } from "../utils/agentSkills.ts";
import type { PersonaView } from "../utils/assignments.ts";
import type { AvatarView, TemplateView } from "../utils/library.ts";
import { tk } from "../../../../app/utils/i18n.ts";
import { useAgentLibrary } from "./useAgentLibrary.ts";

startEach(import.meta.url);

const skill = (name: string, source: string, extra: Partial<LibrarySkill> = {}) => ({ name, source, state: "library", version: "", update: "", ...extra }) as LibrarySkill;
const catalogue = [skill("tdd", "acme/s"), skill("review", "acme/s", { state: "pulled", version: "a", update: "b" }), skill("mine", "")];
const sources = [{ source: "acme/s", commit: "abc1234", available: 2, pulled: 1, adopted: 0, path: "/rt", problem: "" }] as SkillSource[];
const avatars = [{ name: "bach.png", source: "acme/s", state: "offered", version: "", update: "" }] as AvatarView[];
const personas = [{ word: "farrenc", source: "acme/s", state: "offered", update: "" }] as PersonaView[];
const templates = [{ id: "hr", state: "to_pull", source: "" }, { id: "ravel", state: "to_pull", source: "acme/s" }] as TemplateView[];
const reads = ["GET /api/skills", "GET /api/skills/sources", "GET /api/avatars", "GET /api/personas/offered", "GET /api/templates"];

function plays() {
  gateway.on("GET /api/skills", () => catalogue);
  gateway.on("GET /api/skills/sources", () => sources);
  gateway.on("GET /api/avatars", () => avatars);
  gateway.on("GET /api/personas/offered", () => personas);
  gateway.on("GET /api/templates", () => templates);
  gateway.on("GET /api/agents", () => ({ agents: [] }));
}
const count = () => reads.map((r) => gateway.to(r).length);

test("nothing is read off the Library; one read of each list on the arrival", async () => {
  plays();
  const on = shallowRef(false);
  const { unmount } = await mountComposable(() => useAgentLibrary(() => on.value));
  assert.deepEqual(count(), [0, 0, 0, 0, 0]);
  on.value = true;
  await settle();
  assert.deepEqual(count(), [1, 1, 1, 1, 1]);
  await unmount();
});

test("moving from a view to another reads nothing; leaving and coming back reads each list again", async () => {
  plays();
  const on = shallowRef(true);
  const { unmount } = await mountComposable(() => useAgentLibrary(() => on.value));
  assert.deepEqual(count(), [1, 1, 1, 1, 1]);
  on.value = true;   // another view of the Library: `onLibrary` stays true
  await settle();
  assert.deepEqual(count(), [1, 1, 1, 1, 1]);
  on.value = false;
  await settle();
  assert.deepEqual(count(), [1, 1, 1, 1, 1]);
  on.value = true;
  await settle();
  assert.deepEqual(count(), [2, 2, 2, 2, 2]);
  await unmount();
});

test("the tab of each view counts what it holds, by source", async () => {
  plays();
  const { result, unmount } = await mountComposable(() => useAgentLibrary(() => true));
  await settle();
  assert.deepEqual(result.tallies[tk("agent.libraryPage.viewSkills")]!.value, { "acme/s": 2, "": 1 });
  assert.deepEqual(result.tallies[tk("agent.libraryPage.viewAvatars")]!.value, { "acme/s": 1 });
  assert.deepEqual(result.tallies[tk("agent.libraryPage.viewAgents")]!.value, { "acme/s": 1 });   // the package's agent is no one of the sources'
  assert.deepEqual(result.tallies[tk("agent.libraryPage.viewPersonas")]!.value, { "acme/s": 1 });
  assert.deepEqual(result.tallies[tk("agent.libraryPage.viewSources")]!.value, { "acme/s": 1 });
  assert.deepEqual(result.tallies[tk("agent.libraryPage.viewUpdates")]!.value, { "acme/s": 1 });
  await unmount();
});

test("a tally not read yet is null", async () => {
  plays();
  const { result, unmount } = await mountComposable(() => useAgentLibrary(() => false));
  assert.equal(result.tallies[tk("agent.libraryPage.viewSkills")]!.value, null);
  await unmount();
});

test("`refresh` reads each list again, once", async () => {
  plays();
  const { result, unmount } = await mountComposable(() => useAgentLibrary(() => true));
  await settle();
  await result.refresh();
  assert.deepEqual(count(), [2, 2, 2, 2, 2]);
  await unmount();
});

test("a term narrows the tally of each view, and reads nothing: one read of each list, whatever is typed", async () => {
  plays();
  gateway.on("GET /api/personas/offered", () => [{ word: "farrenc", name: "Farrenc", personality: "intraitable sur la justesse", source: "acme/s", state: "offered", update: "" }]);
  const term = shallowRef("");
  const { result, unmount } = await mountComposable(() => useAgentLibrary(() => true, () => term.value));
  await settle();
  term.value = "JUSTESSE";
  await settle();
  assert.deepEqual(result.tallies[tk("agent.libraryPage.viewPersonas")]!.value, { "acme/s": 1 });
  assert.deepEqual(result.tallies[tk("agent.libraryPage.viewSkills")]!.value, {});
  assert.deepEqual(result.tallies[tk("agent.libraryPage.viewAvatars")]!.value, {});
  term.value = "tdd";
  await settle();
  assert.deepEqual(result.tallies[tk("agent.libraryPage.viewSkills")]!.value, { "acme/s": 1 });
  assert.deepEqual(count(), [1, 1, 1, 1, 1], "nothing was read for a term");
  await unmount();
});
