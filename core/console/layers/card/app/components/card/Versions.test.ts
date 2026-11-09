import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { DEMO, FRAMING } from "../../../test/fixtures.ts";
import Versions from "./Versions.vue";

test("a type's versions are drawn the newest first and open, each with the decision that closed it and its note", async () => {
  const { findAll, find } = await mount(Versions, { shelf: FRAMING, card: 1, texts: { 5: "# Cadrage v2" } });
  const versions = findAll("details.card-version");
  assert.deepEqual(versions.map((v) => [v.getAttribute("data-test"), (v as HTMLDetailsElement).open]), [["card-version-2", true], ["card-version-1", false]]);
  assert.match(versions[0]!.querySelector("summary")!.textContent!, /Version 2.*1 fichier.*card-1.*Verdict de cadrage : Go/);
  assert.equal(find("[data-test=card-version-2] pre")!.textContent, "# Cadrage v2");   // a text is shown as it is, once read
  assert.equal(find("[data-test=card-version-1] pre")!.textContent, "…");   // not read yet
  assert.equal(find("[data-test=card-version-1] blockquote")!.textContent, "Garde le tri actuel.");
});

test("the current version says a decision awaits on it; an image is drawn; every file opens", async () => {
  const { find, findAll } = await mount(Versions, { shelf: DEMO, card: 1, texts: {} });
  assert.match(find("[data-test=card-version-1] summary")!.textContent!, /2 fichiers.*décision attendue/);
  assert.deepEqual(findAll("img").map((i) => i.getAttribute("src")), ["/api/cards/1/artifacts/8", "/api/cards/1/artifacts/9"]);
  assert.deepEqual(findAll("figcaption a").map((a) => a.textContent), ["avant.png", "apres.png"]);
});

test("a type with nothing deposited says so", async () => {
  const { find } = await mount(Versions, { shelf: { ...DEMO, count: 0, versions: [] }, card: 1, texts: {} });
  assert.match(find("[data-test=card-versions]")!.textContent!, /Rien n'est encore déposé/);
});
