// The documents an agent keeps (`owns`, ADR 0068), from its page: the paths and the Markdown files under them, read on demand while its
// tab is shown (files are read, never polled), the document open, and the Director's edit written straight in its file. A refusal of the
// brick stays in `failure`. The question to the agent goes through the conversation (useAgentConversation, `tell(id, about)`).
import type { DocumentList, DocumentRead } from "../utils/agentDocuments";

export function useAgentDocuments(id: Ref<string>, shown: Ref<boolean>) {
  const api = useAssignmentsApi();
  const { busy, failure, run } = useAct();
  const held: { data?: Ref<DocumentList | null | undefined> } = {};
  const reading = useAsyncData(
    () => `agent-documents-${id.value}`,
    async () => (shown.value ? keepSame(held.data?.value, await api.documents(id.value)) : (held.data?.value ?? null)),
    { watch: [shown], lazy: true, server: false },
  );
  held.data = reading.data as Ref<DocumentList | null | undefined>;
  const doc = ref<DocumentRead | null>(null);
  const editing = ref(false);
  const draft = ref("");

  /** Reads a document, or closes the one open (an empty path). */
  async function open(path: string): Promise<boolean> {
    editing.value = false;
    doc.value = null;
    if (!path) return true;
    return run(async () => { doc.value = await api.document(id.value, path); });
  }
  /** Begins an edit of the open document, or drops it. */
  const edit = (on: boolean) => { editing.value = on && !!doc.value; draft.value = on && doc.value ? doc.value.text : ""; };
  /** Writes the draft in the document's file; true when it went through. */
  async function save(): Promise<boolean> {
    const open_ = doc.value;
    if (!open_ || !editing.value) return false;
    if (!(await run(async () => { doc.value = await api.editDocument(id.value, open_.path, draft.value); }))) return false;
    editing.value = false;
    await reading.refresh();
    return true;
  }
  return { list: reading.data, doc, editing, draft, busy, failure, open, edit, save };
}
