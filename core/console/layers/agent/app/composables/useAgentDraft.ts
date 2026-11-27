// The state of an edit that two views share (the agent's instructions, a document it keeps): the draft, the text it began from, and whether
// it differs from it, which is what a guard of exit asks. Nothing is read or written here.
export function useAgentDraft() {
  const editing = ref(false);
  const draft = ref("");
  const original = ref("");
  const dirty = computed(() => editing.value && draft.value !== original.value);
  /** Opens a draft that begins as `text`. */
  const begin = (text: string) => { editing.value = true; draft.value = text; original.value = text; };
  /** Drops the draft, whatever it held. */
  const stop = () => { editing.value = false; draft.value = ""; original.value = ""; };
  return { editing, draft, original, dirty, begin, stop };
}
