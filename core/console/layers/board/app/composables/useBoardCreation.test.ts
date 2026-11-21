import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, startEach } from "../../../../test/composable.ts";
import { useBoardCreation } from "./useBoardCreation.ts";

startEach(import.meta.url);

test("a board asked for takes its files as uploads in base64, none sent when there are none, and the form is empty again", async () => {
  gateway.on("POST /api/boards", { session: "s1" });
  const { result, unmount } = await mountComposable(() => useBoardCreation());
  result.form.value = { ...result.form.value, name: "Flux" };
  assert.equal(await result.submit(), "s1");
  assert.deepEqual(gateway.to("POST /api/boards").at(-1)!.body, { name: "Flux", brief: "", repository: "", clone: "" });
  result.form.value = { ...result.form.value, name: "Flux", files: [new File(["bonjour"], "n.txt")] };
  assert.equal(await result.submit(), "s1");
  assert.deepEqual(gateway.to("POST /api/boards").at(-1)!.body, { name: "Flux", brief: "", repository: "", clone: "", files: [{ name: "n.txt", data: "Ym9uam91cg==" }] });
  assert.deepEqual(result.form.value.files, []);
  await unmount();
});
