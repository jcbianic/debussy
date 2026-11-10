import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Files from "./Files.vue";

const file = (name: string, kind: string, label = name) => ({ name, label, kind, type: "x/y" });

test("an image and a video are drawn, any other file is a link, all served by the session's route", async () => {
  const { find, findAll } = await mount(Files, { session: "s 1", files: [file("a-p.png", "image", "p.png"), file("b-c.mp4", "video"), file("c-n.txt", "text", "n.txt"), file("d-z.zip", "other", "z.zip")] });
  assert.equal(find("[data-test=file-image] img")?.getAttribute("src"), "/api/sessions/s%201/files/a-p.png");
  assert.equal(find("[data-test=file-video]")?.getAttribute("src"), "/api/sessions/s%201/files/b-c.mp4");
  assert.deepEqual(findAll("[data-test=file-link]").map((a) => [a.textContent, a.getAttribute("href")]), [["n.txt", "/api/sessions/s%201/files/c-n.txt"], ["z.zip", "/api/sessions/s%201/files/d-z.zip"]]);
});

test("nothing is drawn for a message without files", async () => {
  const { find } = await mount(Files, { session: "s", files: [] });
  assert.equal(find("[data-test=files]"), null);
});
