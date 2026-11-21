import { test } from "node:test";
import assert from "node:assert/strict";
import { attachedName, toUpload } from "./upload.ts";

test("a file is told to the gateway by its name and its bytes in base64", async () => {
  assert.deepEqual(await toUpload(new File(["bonjour"], "a b.txt")), { name: "a b.txt", data: "Ym9uam91cg==" });
});

test("a kept file is called by the name it was sent with", () => {
  assert.equal(attachedName("0a1b2c3d4e5f-photo.png"), "photo.png");
  assert.equal(attachedName("photo.png"), "photo.png");
});
