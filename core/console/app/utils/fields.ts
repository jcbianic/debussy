
export type TextField = HTMLInputElement | HTMLTextAreaElement;

export const NO_EXTENSION = "data-no-extension";

const TEXT_TYPES = new Set(["text", "search", "tel", "url"]);

export function textField(target: EventTarget | null): TextField | null {
  const el = target as Element | null;
  if (!el || typeof el.closest !== "function" || el.closest(`[${NO_EXTENSION}]`)) return null;
  const isText = el.tagName === "TEXTAREA" || (el.tagName === "INPUT" && TEXT_TYPES.has((el as HTMLInputElement).type));
  const field = el as TextField;
  return isText && !field.readOnly && !field.disabled ? field : null;
}

export function trackActiveField(doc: Document, set: (field: TextField | null) => void): () => void {
  const focus = (e: Event) => set(textField(e.target));
  const blur = () => set(null);
  doc.addEventListener("focusin", focus);
  doc.addEventListener("focusout", blur);
  return () => { doc.removeEventListener("focusin", focus); doc.removeEventListener("focusout", blur); };
}

/** Write `text` in the field, where its caret is (replacing what is selected), as typing does: the native setter of its value, then an
 * `input` event, which is what `v-model` listens to; setting `value` alone would leave whoever binds the field with the old text. */
export function writeField(field: TextField, text: string): void {
  const at = field.selectionStart ?? field.value.length;
  const end = field.selectionEnd ?? at;
  const proto = field.tagName === "TEXTAREA" ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
  Object.getOwnPropertyDescriptor(proto, "value")!.set!.call(field, field.value.slice(0, at) + text + field.value.slice(end));
  field.setSelectionRange(at + text.length, at + text.length);
  field.dispatchEvent(new Event("input", { bubbles: true }));
}
