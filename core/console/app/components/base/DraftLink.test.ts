import { test } from "node:test";
import assert from "node:assert/strict";
import { nextTick, ref } from "vue";
import { mount } from "../../../test/mount.ts";
import { nuxt } from "../../../test/nuxt.ts";
import { inLanguage } from "../../../test/i18n.ts";
import DraftLink from "./DraftLink.vue";

test("the link shows only while a gesture waits in the draft, and opens the header's indicator", async () => {
  const draft = ref<{ armed: boolean; count: number } | null>(null);
  nuxt.data.set("instance-draft", { data: draft, error: ref(null) });
  const { find } = await mount(DraftLink);
  assert.equal(find("[data-test=draft-link]"), null, "nothing read yet");
  draft.value = { armed: false, count: 2 };
  await nextTick();
  assert.equal(find("[data-test=draft-link]"), null, "an instance written in place has no draft");
  draft.value = { armed: true, count: 2 };
  await nextTick();
  assert.equal(find("[data-test=draft-link]")!.textContent, "voir le brouillon");
  (find("[data-test=draft-link]") as HTMLButtonElement).click();
  assert.equal(nuxt.states.get("instance-draft-open")!.value, true);
  await inLanguage("en", async () => assert.equal((await mount(DraftLink)).find("[data-test=draft-link]")!.textContent, "see the draft"));
  nuxt.data.clear(); nuxt.states.clear();
});
