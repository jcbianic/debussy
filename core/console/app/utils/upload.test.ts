import { test } from "node:test";
import assert from "node:assert/strict";
import { toUpload } from "./upload.ts";

test("a file is told to the gateway by its name and its bytes in base64", async () => {
  assert.deepEqual(await toUpload(new File(["bonjour"], "a b.txt")), { name: "a b.txt", data: "Ym9uam91cg==" });
});
