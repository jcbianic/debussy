import type { Ref } from "vue";

/** What a field holds leaves it as it is sent, not once the send is answered: the change stream (ADR 0087) may draw the message in the thread first, and the reader would see it twice.
 *  A send refused puts it back, before what was written since. */
export async function sendSessionDraft(field: { text: Ref<string>; files: Ref<File[] | undefined> }, send: (text: string, files: File[]) => Promise<unknown>) {
  const [text, files] = [field.text.value, field.files.value ?? []];
  field.text.value = "";
  field.files.value = [];
  try { await send(text, files); } catch (e) {
    field.text.value = [text, field.text.value].filter(Boolean).join("\n\n");
    field.files.value = [...files, ...(field.files.value ?? [])];
    throw e;
  }
}
