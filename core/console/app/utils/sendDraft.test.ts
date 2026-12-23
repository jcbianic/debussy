import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { sendDraft } from "./sendDraft.ts";

const field = (text: string, files: File[] = []) => ({ text: ref(text), files: ref<File[] | undefined>(files) });
const [first, second] = [new File(["1"], "1.txt"), new File(["2"], "2.txt")];

test("a draft has left its field when its send begins, and what is written meanwhile stays", async () => {
  const f = field("bonjour", [first]);
  await sendDraft(f, async (text, files) => {
    assert.deepEqual([text, files], ["bonjour", [first]]);
    assert.deepEqual([f.text.value, f.files.value], ["", []]);
    f.text.value = "et aussi";
  });
  assert.equal(f.text.value, "et aussi");
});

test("a draft refused comes back as it was, before what was written since, and the refusal is its caller's", async () => {
  const f = field(" bonjour\n", [first]);
  const refused = async () => { throw new Error("refusé"); };
  await assert.rejects(sendDraft(f, refused), /refusé/);
  assert.deepEqual([f.text.value, f.files.value], [" bonjour\n", [first]]);
  await assert.rejects(sendDraft(f, async () => { f.text.value = "et aussi"; f.files.value = [second]; await refused(); }), /refusé/);
  assert.deepEqual([f.text.value, f.files.value], [" bonjour\n\n\net aussi", [first, second]]);
});
