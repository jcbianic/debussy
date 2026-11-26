// The Director's edit of an agent's instructions, from its page (card 193, T2): the text and the fingerprint of the file are read when the
// edit begins, the draft is written under that fingerprint, and a file that moved meanwhile is a conflict (409) that keeps the draft: the
// Director sees the gap, then restarts from the new fingerprint; nothing is ever written over a file they have not seen. The leave guard
// (`cancel` asks when the draft changed) is the page's too, through `dirty`. The commit is not here yet: a write is « written ».
import { lineDiff, type Instructions } from "../utils/agentInstructions";

export function useAgentInstructions(id: Ref<string>, refresh: () => Promise<unknown>) {
  const api = useAssignmentsApi();
  const tongue = useTongue();
  const text = useAgentDraft();
  const fingerprint = ref("");
  const conflict = ref<Instructions | null>(null);   // the file as it is now, once a write found it moved
  const failure = ref("");
  const busy = ref(false);
  const written = ref(false);
  const asking = ref(false);   // « Abandonner les modifications ? » is asked
  const gap = computed(() => (conflict.value ? lineDiff(text.original.value, conflict.value.text) : []));

  async function guarded<T>(fn: () => Promise<T>): Promise<T | undefined> {
    busy.value = true; failure.value = "";
    try { return await fn(); } catch (e) { failure.value = errorText(e, tongue.value); return undefined; } finally { busy.value = false; }
  }
  /** Reads the file and opens a draft of its text; false when it cannot be read. */
  async function edit(): Promise<boolean> {
    const now = await guarded(() => api.instructions(id.value));
    if (!now) return false;
    fingerprint.value = now.fingerprint; conflict.value = null; written.value = false; asking.value = false;
    text.begin(now.text);
    return true;
  }
  /** Writes the draft under the fingerprint it was read with; true when the file took it. A moved file keeps the editor and the draft. */
  async function save(): Promise<boolean> {
    if (!text.dirty.value || busy.value) return false;
    busy.value = true; failure.value = "";
    try {
      await api.editInstructions(id.value, text.draft.value, fingerprint.value);
    } catch (e) {
      if ((e as { statusCode?: number }).statusCode === 409) {
        try { conflict.value = await api.instructions(id.value); } catch (r) { failure.value = errorText(r, tongue.value); }
      } else failure.value = errorText(e, tongue.value);
      busy.value = false;
      return false;
    }
    busy.value = false;
    text.stop(); conflict.value = null; asking.value = false; written.value = true;
    await refresh();
    return true;
  }
  /** Goes on from the file as it is now, with the draft as it is. */
  function restart() {
    if (!conflict.value) return;
    fingerprint.value = conflict.value.fingerprint;
    conflict.value = null;
  }
  /** Leaves the editor: at once when nothing changed, else asks. */
  function cancel() { if (text.dirty.value) asking.value = true; else abandon(); }
  /** Drops the draft, whatever it held. */
  function abandon() { text.stop(); conflict.value = null; asking.value = false; }
  /** Stays in the editor. */
  const keep = () => { asking.value = false; };
  return { editing: text.editing, draft: text.draft, dirty: text.dirty, conflict, gap, failure, busy, written, asking, edit, save, restart, cancel, abandon, keep };
}
