import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, settle, startEach } from "../../../../test/composable.ts";
import type { LibrarySkill, SkillSource } from "../utils/agentSkills.ts";
import type { AvatarView } from "../utils/library.ts";
import { useLibrary } from "./useLibrary.ts";

startEach(import.meta.url);

const catalogue = [{ name: "tdd", description: "", source: "acme/s", path: "tdd", state: "library", version: "", update: "", origin: "", agents: [], installed: false }] as LibrarySkill[];
const sources = [{ source: "acme/s", commit: "abc1234", skills: 1, path: "/rt", problem: "" }] as SkillSource[];

const avatars = [{ name: "bach.png", source: "acme/s", state: "offered", version: "", update: "" }] as AvatarView[];

function plays() {
  gateway.on("GET /api/skills", () => catalogue);
  gateway.on("GET /api/skills/sources", () => sources);
  gateway.on("GET /api/avatars", () => avatars);
}

test("the page reads the whole catalogue and the libraries once", async () => {
  plays();
  const { result, unmount } = await mountComposable(() => useLibrary());
  await settle();
  assert.deepEqual(gateway.to("GET /api/skills")[0]?.query, { agent: "" });
  assert.equal(result.catalogue.value?.[0]?.name, "tdd");
  assert.equal(result.sources.value?.[0]?.commit, "abc1234");
  assert.equal(result.avatars.value?.[0]?.name, "bach.png");
  await unmount();
});

test("plugging, checking, pulling, upgrading and unplugging go to their routes, then everything is read again", async () => {
  plays();
  gateway.on("POST /api/skills/sources", () => sources[0]);
  gateway.on("POST /api/skills/sources/update", () => sources);
  gateway.on("POST /api/skills/pull", () => ["tdd"]);
  gateway.on("POST /api/skills/upgrade", () => []);
  gateway.on("POST /api/skills/sources/remove", () => undefined);
  const { result, unmount } = await mountComposable(() => useLibrary());
  await settle();
  assert.equal(await result.plug("acme/s"), true);
  assert.equal(await result.check(), true);
  assert.equal(await result.pull(["tdd"]), true);
  assert.equal(await result.upgrade([]), true);
  assert.equal(await result.unplug("acme/s"), true);
  assert.deepEqual(gateway.to("POST /api/skills/sources")[0]?.body, { source: "acme/s" });
  assert.deepEqual(gateway.to("POST /api/skills/pull")[0]?.body, { skills: ["tdd"] });
  assert.deepEqual(gateway.to("POST /api/skills/upgrade")[0]?.body, { skills: [] });
  assert.deepEqual(gateway.to("POST /api/skills/sources/remove")[0]?.body, { source: "acme/s" });
  assert.equal(gateway.to("GET /api/skills").length, 6);
  assert.equal(gateway.to("GET /api/avatars").length, 6);
  await unmount();
});

test("a skill written is returned; a refusal is kept with its why, nothing returned and nothing read again", async () => {
  plays();
  let refuse = false;
  gateway.on("POST /api/skills/write", () => {
    if (refuse) throw gateway.failure(409, "review existe déjà");
    return { skill: { ...catalogue[0], name: "review", state: "own" }, text: "", files: [], diff: [] };
  });
  const { result, unmount } = await mountComposable(() => useLibrary());
  await settle();
  assert.equal((await result.write("review", "Check"))?.skill.name, "review");
  assert.deepEqual(gateway.to("POST /api/skills/write")[0]?.body, { name: "review", description: "Check" });
  refuse = true;
  assert.equal(await result.write("review", ""), null);
  assert.match(result.failure.value, /existe déjà/);
  assert.equal(gateway.to("GET /api/skills").length, 2);
  await unmount();
});

test("avatars are pulled by their route, then everything is read again; a refusal of the brick is kept with its why", async () => {
  plays();
  let refuse = false;
  gateway.on("POST /api/avatars/pull", () => {
    if (refuse) throw gateway.failure(409, "avatars/bach.png existe déjà");
    return ["bach.png"];
  });
  const { result, unmount } = await mountComposable(() => useLibrary());
  await settle();
  assert.equal(await result.pullAvatars(["bach.png"]), true);
  assert.deepEqual(gateway.to("POST /api/avatars/pull")[0]?.body, { avatars: ["bach.png"] });
  assert.equal(gateway.to("GET /api/avatars").length, 2);
  refuse = true;
  assert.equal(await result.pullAvatars(["bach.png"]), false);
  assert.match(result.failure.value, /existe déjà/);
  assert.equal(gateway.to("GET /api/avatars").length, 2);
  await unmount();
});

test("an avatar is replaced or kept by its route, then everything is read again; a refusal is kept with its why", async () => {
  plays();
  let refuse = false;
  gateway.on("POST /api/avatars/bach.png/replace", () => undefined);
  gateway.on("POST /api/avatars/bach.png/keep", () => {
    if (refuse) throw gateway.failure(409, "rien n'a changé");
    return undefined;
  });
  const { result, unmount } = await mountComposable(() => useLibrary());
  await settle();
  assert.equal(await result.replace("bach.png"), true);
  assert.equal(gateway.to("POST /api/avatars/bach.png/replace").length, 1);
  assert.equal(await result.keep("bach.png"), true);
  assert.equal(gateway.to("GET /api/avatars").length, 3);
  refuse = true;
  assert.equal(await result.keep("bach.png"), false);
  assert.match(result.failure.value, /rien n'a changé/);
  await unmount();
});
