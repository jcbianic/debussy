import { test } from "node:test";
import assert from "node:assert/strict";
import { inLanguage } from "../../test/i18n.ts";
import { mountComposable, startEach } from "../../test/composable.ts";
import { tk } from "../utils/i18n.ts";
import { useLabel } from "./useLabel.ts";

startEach(import.meta.url);

test("a key carried by data is said in the reader's language, params included", async () => {
  const { result, unmount } = await mountComposable(() => useLabel());
  assert.equal(result(tk("shell.observability.label")), "Observabilité");
  assert.equal(result(tk("shell.titleIn"), { page: "Sessions", section: "Observabilité" }), "Sessions · Observabilité");
  await inLanguage("en", () => assert.equal(result(tk("shell.observability.label")), "Observability"));
  await unmount();
});

