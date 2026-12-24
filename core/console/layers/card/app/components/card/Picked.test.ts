import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { inLanguage } from "../../../../../test/i18n.ts";
import Picked from "./Picked.vue";

const picked = { card: 686, routine: "relance", routine_label: "Relance", why: "courte, déjà décrite." };
const said = (e: Element | null) => e!.textContent!.replace(/\s+/g, " ").trim();

test("670: an armed card says in its head which routine armed it, why, and which card chose it", async () => {
  const { find } = await mount(Picked, { picked });
  assert.equal(said(find("[data-test=card-picked]")), "Armée par « Relance » : courte, déjà décrite. choisie par la carte n° 686");
  await inLanguage("en", async () => { assert.equal(said((await mount(Picked, { picked })).find("[data-test=card-picked]")), "Armed by “Relance”: courte, déjà décrite. chosen by card no. 686"); });
});

test("670: a routine gone from the board's file is named by its id, which the card's read gives as its label; no reason, no colon", async () => {
  const { find } = await mount(Picked, { picked: { ...picked, routine_label: "relance", why: "" } });
  assert.equal(said(find("[data-test=card-picked]")), "Armée par « relance » choisie par la carte n° 686");
});
