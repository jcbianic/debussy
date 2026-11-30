// The Director's edit of an agent's instructions, from its page: the text and the fingerprint of the file are read when the
// edit begins, the draft is written under that fingerprint, and a file that moved meanwhile is a conflict (409) that keeps the draft: the
// Director sees the gap, then restarts from the new fingerprint; nothing is ever written over a file they have not seen. The leave guard
// (`cancel` asks when the draft changed) is the page's too, through `dirty`. The commit is read from the file itself (`commit`: written, committing, committed, failed), every 2 s while it goes, and a retry is the same write again.
import { agentDiffLines, type Instructions } from "../utils/agentInstructions";

/** `shown`: whether the tab is the page's (nothing is read otherwise). */
export function useAgentInstructions(id: Ref<string>, refresh: () => Promise<unknown>, shown: () => boolean = () => true) {
  const api = useAssignmentsApi();
  const tongue = useTongue();
  const text = useAgentDraft();
  const fingerprint = ref("");
  const conflict = ref<Instructions | null>(null);   // the file as it is now, once a write found it moved
  const failure = ref("");
  const busy = ref(false);
  const message = ref("");   // the commit's message, offered filled in and optional
  const held: { data?: Ref<Instructions | null | undefined> } = {};
  const read = useAsyncData(
    () => `agent-instructions-${id.value}`,
    async () => (shown() ? keepSame(held.data?.value, await api.instructions(id.value)) : null),
    { watch: [id, shown], lazy: true, server: false },
  );
  held.data = read.data as Ref<Instructions | null | undefined>;
  const commit = computed(() => read.data.value?.commit ?? null);
  usePolling(read.refresh, { key: () => `agent-instructions-${id.value}:commit`, ms: 2000, during: () => shown() && commit.value?.state === "committing", outside: true });
  const subject = () => `agent(${id.value}) : instructions`;
  const asking = ref(false);   // « Abandonner les modifications ? » is asked
  const gap = computed(() => (conflict.value ? agentDiffLines(text.original.value, conflict.value.text) : []));

  async function guarded<T>(fn: () => Promise<T>): Promise<T | undefined> {
    busy.value = true; failure.value = "";
    try { return await fn(); } catch (e) { failure.value = errorText(e, tongue.value); return undefined; } finally { busy.value = false; }
  }
  /** Reads the file and opens a draft of its text; false when it cannot be read. */
  async function edit(): Promise<boolean> {
    const now = await guarded(() => api.instructions(id.value));
    if (!now) return false;
    fingerprint.value = now.fingerprint; conflict.value = null; asking.value = false; message.value = subject();
    text.begin(now.text);
    return true;
  }
  /** Writes the draft under the fingerprint it was read with; true when the file took it. A moved file keeps the editor and the draft. */
  async function save(): Promise<boolean> {
    if (!text.dirty.value || busy.value) return false;
    busy.value = true; failure.value = "";
    try {
      read.data.value = (await api.edit(id.value, { instructions: text.draft.value, fingerprint: fingerprint.value, message: message.value.trim() })).instructions;
    } catch (e) {
      if ((e as { statusCode?: number }).statusCode === 409) {
        try { conflict.value = await api.instructions(id.value); } catch (r) { failure.value = errorText(r, tongue.value); }
      } else failure.value = errorText(e, tongue.value);
      busy.value = false;
      return false;
    }
    busy.value = false;
    text.stop(); conflict.value = null; asking.value = false;
    await refresh();
    return true;
  }
  /** Asks the commit again: the same text under the file's present fingerprint, which writes nothing and has the steward asked once more. */
  async function retry(): Promise<boolean> {
    const now = read.data.value;
    if (!now || busy.value) return false;
    const done = await guarded(() => api.edit(id.value, { instructions: now.text, fingerprint: now.fingerprint, message: message.value.trim() || subject() }));
    if (!done) return false;
    read.data.value = done.instructions;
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
  return { editing: text.editing, draft: text.draft, dirty: text.dirty, conflict, gap, failure, busy, commit, message, asking, edit, save, retry, restart, cancel, abandon, keep };
}
