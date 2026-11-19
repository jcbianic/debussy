import { test } from "node:test";
import assert from "node:assert/strict";
import { inLanguage } from "../../test/i18n.ts";
import { mountComposable, startEach } from "../../test/composable.ts";
import { extensionSpecs } from "../utils/keys.ts";
import { tk } from "../utils/i18n.ts";
import { useLabel, useTongue } from "./useLabel.ts";

startEach(import.meta.url);

test("a key carried by data is said in the reader's language, params included", async () => {
  const { result, unmount } = await mountComposable(() => useLabel());
  assert.equal(result(tk("shell.observability.label")), "Observabilité");
  assert.equal(result(tk("shell.titleIn"), { page: "Sessions", section: "Observabilité" }), "Sessions · Observabilité");
  await inLanguage("en", () => assert.equal(result(tk("shell.observability.label")), "Observability"));
  await unmount();
});

test("TRANSITION: the tongue knows a key from a text, so an extension's label that is not a key is shown as it is", async () => {
  const { result, unmount } = await mountComposable(() => useTongue());
  const declared = [{ id: "voice.dictate", label: "Dicter dans le champ actif" }, { id: "x.go", label: "shell.palette.groups.go" }];
  assert.deepEqual(extensionSpecs(declared, result.value).map((c) => c.label), ["Dicter dans le champ actif", "Aller à"]);
  await inLanguage("en", () => assert.deepEqual(extensionSpecs(declared, result.value).map((c) => c.label), ["Dicter dans le champ actif", "Go to"]));
  await unmount();
});
