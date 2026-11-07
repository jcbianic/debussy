import { test } from "node:test";
import assert from "node:assert/strict";
import { computed, ref } from "vue";
import { stable } from "./stable.ts";

test("stable : un calcul dont les entrées gardent leur identité rend le même résultat, et ne réveille pas ses dépendants", () => {
  const list = ref<{ id: number }[]>([{ id: 1 }]);
  const noise = ref(0);
  let made = 0, downstream = 0;
  // `noise` change à chaque tour, mais l'entrée du calcul (la liste) non.
  const mapped = stable(() => [(noise.value, list.value)] as const, (l) => (made++, l.map((x) => x.id)));
  const reader = computed(() => (downstream++, mapped.value.length));
  assert.equal(reader.value, 1);
  noise.value++;
  assert.equal(reader.value, 1);
  assert.equal(made, 1, "pas de recalcul : l'entrée est la même");
  assert.equal(downstream, 1, "le dépendant n'est pas réveillé");
  list.value = [{ id: 1 }, { id: 2 }];
  assert.equal(reader.value, 2);
  assert.equal(made, 2);
  assert.equal(downstream, 2);
});

test("stable : plusieurs entrées, une seule qui change suffit à recalculer", () => {
  const a = ref("x"), b = ref(1);
  let made = 0;
  const out = stable(() => [a.value, b.value] as const, (x, y) => (made++, `${x}${y}`));
  assert.equal(out.value, "x1");
  b.value = 2;
  assert.equal(out.value, "x2");
  assert.equal(made, 2);
});
