import { test } from "node:test";
import assert from "node:assert/strict";
import { styleMatch, styleSample, styleSettings, styleTitle, stylesOrdered, stylesTally, type StyleOffer } from "./styles.ts";

const offer = (word: string, state: StyleOffer["state"], extra: Partial<StyleOffer> = {}) => ({ word, state, name: "", base: "partition", values: {}, ...extra }) as StyleOffer;

test("the styles to pull come before the pulled, by word; a style is read by its name, else its word", () => {
  assert.deepEqual(stylesOrdered([offer("b", "pulled"), offer("z", "to_pull"), offer("a", "to_pull")]).map((o) => o.word), ["a", "z", "b"]);
  assert.equal(styleTitle(offer("sobre", "pulled", { name: "Sobre" })), "Sobre");
  assert.equal(styleTitle(offer("sobre", "pulled")), "sobre");
});

test("what a style sets, as its screen shows it: its base first, then each value by key, as the file gives it", () => {
  const settings = styleSettings(offer("sobre", "to_pull", { values: { radius: 4, glass: false, density: 1.2, "font-ui": "Rubik" } }));
  assert.deepEqual(settings, [["base", "partition"], ["density", "1.2"], ["font-ui", "Rubik"], ["glass", "false"], ["radius", "4"]]);
});

test("the styles are tallied by source", () => {
  assert.deepEqual(stylesTally([{ source: "a" }, { source: "b" }, { source: "b" }]), { a: 1, b: 2 });
});

test("a style offered shows under the source chosen alone, and the tally of the view says as many", () => {
  const offers = [{ word: "a", source: "x/s" }, { word: "c", source: "y/t" }] as StyleOffer[];
  for (const source of ["x/s", "y/t", "z/u"]) assert.equal(stylesTally(offers)[source] ?? 0, offers.filter((o) => styleMatch(o, { source })).length);
});

test("a style offered answers a term as a palette does, and the tally says as many", () => {
  const offers = [{ word: "partition", name: "Partition", source: "x/s" }, { word: "dawn", name: "", source: "y/t" }] as StyleOffer[];
  assert.deepEqual(stylesTally(offers, "PARTITION"), { "x/s": 1 });
  for (const q of ["", "partition", "zzz"]) for (const source of ["x/s", "y/t"])
    assert.equal(stylesTally(offers, q)[source] ?? 0, offers.filter((o) => styleMatch(o, { source, q })).length);
});

test("a style's sample takes the radius it sets, the panel's own radius else the same, and nothing it leaves to its base", () => {
  assert.deepEqual(styleSample(offer("a", "to_pull", { values: { radius: 4 } })), { "--sk-sample-radius": "4px", "--sk-sample-panel-radius": "4px" });
  assert.deepEqual(styleSample(offer("a", "to_pull", { values: { radius: 4, "panel-radius": 12 } })), { "--sk-sample-radius": "4px", "--sk-sample-panel-radius": "12px" });
  assert.deepEqual(styleSample(offer("a", "to_pull", { values: { "panel-radius": 12 } })), { "--sk-sample-panel-radius": "12px" });
  assert.deepEqual(styleSample(offer("a", "to_pull")), {});
});
