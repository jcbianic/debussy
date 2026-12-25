import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { startEach } from "../../../../../test/composable.ts";
import Versions from "./Versions.vue";

startEach(import.meta.url);

const version = (commit: string, authors: unknown[] = []) => ({ commit, at: "2026-12-25T10:32:00Z", subject: commit, body: "", created: false, added: 1, removed: 1, lines: [], authors });

test("the column of the authors is not drawn while no version has one, and comes back as soon as one does", async () => {
  const { find, findAll, set } = await mount(Versions, { versions: [version("bbbbbbb"), version("aaaaaaa")], owners: {} });
  assert.equal(findAll(".board-version__who").length, 0);
  assert.equal(find("[data-test=board-versions]")!.hasAttribute("data-authored"), false);
  await set({ versions: [version("bbbbbbb", [{ author: "director", author_name: "director", persona: null, place: "", place_name: "" }]), version("aaaaaaa")] });
  assert.equal(findAll(".board-version__who").length, 2);
  assert.ok(find("[data-test=board-versions]")!.hasAttribute("data-authored"));
});
