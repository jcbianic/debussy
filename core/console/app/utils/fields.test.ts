import { test } from "node:test";
import assert from "node:assert/strict";
import { createApp, h, nextTick, ref, vModelText, withDirectives, type Ref } from "vue";
import { NO_EXTENSION, textField, trackActiveField, writeField } from "./fields.ts";

const html = (markup: string) => { const box = document.createElement("div"); box.innerHTML = markup; document.body.append(box); return box; };

test("a text field is a textarea or an input of a text type; the rest is none", () => {
  const box = html(`<textarea id="t"></textarea><input id="a"><input id="b" type="search"><input id="c" type="url"><input id="d" type="tel">
    <input id="p" type="password"><input id="f" type="file"><input id="n" type="number"><input id="m" type="date"><input id="k" type="checkbox">
    <input id="r" readonly><input id="x" disabled><button id="btn"></button>`);
  const is = (id: string) => textField(box.querySelector(`#${id}`)) !== null;
  assert.deepEqual(["t", "a", "b", "c", "d"].map(is), [true, true, true, true, true]);
  assert.deepEqual(["p", "f", "n", "m", "k", "r", "x", "btn"].map(is), [false, false, false, false, false, false, false, false]);
  assert.equal(textField(null), null);
  assert.equal(textField(document), null);
  box.remove();
});

test("a mark on the field, or on what holds it, excludes it", () => {
  const box = html(`<textarea id="own" ${NO_EXTENSION}></textarea><div ${NO_EXTENSION}><input id="inside"></div><input id="free">`);
  assert.deepEqual(["own", "inside", "free"].map((id) => textField(box.querySelector(`#${id}`)) !== null), [false, false, true]);
  box.remove();
});

test("the active field follows the focus, and nothing follows once it is stopped", () => {
  const box = html(`<textarea id="t"></textarea><input id="p" type="password"><button id="b"></button>`);
  const seen: (string | null)[] = [];
  const stop = trackActiveField(document, (f) => seen.push(f?.id ?? null));
  const go = (type: string, id: string) => box.querySelector(`#${id}`)!.dispatchEvent(new FocusEvent(type, { bubbles: true }));
  go("focusin", "t");
  go("focusin", "p");  // a password is no field
  go("focusout", "p");
  go("focusin", "b");
  stop();
  go("focusin", "t");
  assert.deepEqual(seen, ["t", null, null, null]);
  box.remove();
});

test("a text written in a field is typed in: it lands at the caret, replaces the selection, and a v-model follows", async () => {
  const text = ref("bonjour le monde");
  const area = ref("");
  const host = document.createElement("div");
  document.body.append(host);
  const bind = (tag: string, model: Ref<string>) => withDirectives(h(tag, { "onUpdate:modelValue": (v: string) => (model.value = v) }), [[vModelText, model.value]]);
  const app = createApp({ render: () => h("div", [bind("input", text), bind("textarea", area)]) });
  app.mount(host);
  await nextTick();
  // a native field under Vue's v-model: the same event Nuxt UI's UInput and UTextarea bind under (proved on both in the browser, e2e)
  const input = host.querySelector("input")!;
  input.setSelectionRange(8, 10);  // « le »
  writeField(input, "ce");
  assert.equal(input.value, "bonjour ce monde");
  assert.equal(text.value, "bonjour ce monde");  // the binding followed
  assert.equal(input.selectionStart, 10);
  writeField(input, "!");
  assert.equal(text.value, "bonjour ce! monde");
  writeField(host.querySelector("textarea")!, "un\nautre");  // an empty textarea, its caret at 0
  assert.equal(area.value, "un\nautre");
  app.unmount();
  host.remove();
});
