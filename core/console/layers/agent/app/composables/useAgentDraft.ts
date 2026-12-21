export function useAgentDraft() {
  const editing = ref(false);
  const draft = ref("");
  const original = ref("");
  const dirty = computed(() => editing.value && draft.value !== original.value);
  const begin = (text: string) => { editing.value = true; draft.value = text; original.value = text; };
  const stop = () => { editing.value = false; draft.value = ""; original.value = ""; };
  return { editing, draft, original, dirty, begin, stop };
}
