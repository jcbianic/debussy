import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, startEach } from "../../../../test/composable.ts";
import { useSessionCreation } from "./useSessionCreation.ts";

startEach(import.meta.url);

test("files alone make a first message; they go as uploads in base64 and the form is empty again", async () => {
  gateway.on("POST /api/sessions", { session: "s1" });
  const { result, unmount } = await mountComposable(() => useSessionCreation());
  assert.equal(result.ready.value, false);
  result.form.value = { ...result.form.value, files: [new File(["bonjour"], "n.txt")] };
  assert.equal(result.ready.value, true);
  assert.equal(await result.submit(), "s1");
  const body = gateway.to("POST /api/sessions").at(-1)!.body as { text: string; files: unknown };
  assert.deepEqual([body.text, body.files], ["", [{ name: "n.txt", data: "Ym9uam91cg==" }]]);
  assert.deepEqual(result.form.value.files, []);
  await unmount();
});
