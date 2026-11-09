import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { CardTypes } from "../../utils/cards.ts";
import Types from "./Types.vue";

const type = (id: string, label: string, states: string[], description = "") => ({ id, label, description, states, birth: states[0]!, sources: {}, success: [states.at(-1)!], failure: [] });
const TYPES: CardTypes = {
  boards: [
    { board: "flux", name: "Le flux", off_type: 2, types: [
      { type: type("rapide", "Rapide", ["todo", "done"], "Un petit changement."), in_progress: 3, success: 1, failure: 0 },
      { type: type("analyse", "Analyse", ["todo", "answered"]), in_progress: 0, success: 0, failure: 4 },
    ] },
    { board: "nu", name: "Sans type", off_type: 0, types: [] },
  ],
  unboarded: 5,
};
const text = (el: Element | null) => el?.textContent?.replace(/\s+/g, " ").trim();

test("each board's types are drawn with their path and their cards counted, each leading to its cards", async () => {
  const { find, findAll } = await mount(Types, { types: TYPES, chosen: { board: "flux", type: "analyse" } });
  const rows = findAll("[data-test=card-types-flux] [data-test=card-type-row]");
  const cells = (r: Element) => [...r.querySelectorAll("td")].map(text);
  assert.deepEqual(rows.map(cells), [["RapideUn petit changement.", "todo → done", "3", "1", "0"], ["Analyse", "todo → answered", "0", "0", "4"]]);
  assert.equal(rows[0]!.querySelector("a")!.getAttribute("href"), "/cards?board=flux&type=rapide");
  assert.deepEqual(rows.map((r) => r.getAttribute("aria-current")), [null, "true"]);   // the type chosen
  assert.equal(text(find("[data-test=card-off-type]")), "2 carte(s) dont le type n'est plus déclaré.");
  assert.match(text(find("[data-test=card-types-nu]"))!, /Pas encore de type de carte/);
  assert.equal(text(find("[data-test=card-unboarded]")), "5 carte(s) sans board.");
});
