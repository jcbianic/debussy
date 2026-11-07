import assert from "node:assert/strict";
import { test } from "node:test";
import { createSetupOnce } from "./setupOnce.ts";

test("rien n'est créé hors de la portée d'un composant, et sans avertissement", () => {
  let made = 0;
  const get = createSetupOnce(() => ++made, () => false);
  assert.equal(get(), undefined);
  assert.equal(get(), undefined);
  assert.equal(made, 0);
});

test("la valeur naît au premier appel dans un composant, puis est gardée", () => {
  let made = 0;
  let inside = false;
  const get = createSetupOnce(() => ({ id: ++made }), () => inside);
  assert.equal(get(), undefined);   // le plugin Nuxt, hors composant
  inside = true;
  const first = get();
  assert.deepEqual(first, { id: 1 });
  inside = false;
  assert.equal(get(), first);       // gardée, même hors de la portée ensuite
  assert.equal(made, 1);
});
