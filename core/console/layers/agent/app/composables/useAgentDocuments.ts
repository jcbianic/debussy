// read on demand while its tab is shown (files, never polled); the Director's edit is written straight in its file
import type { DocumentList, DocumentRead } from "../utils/agentDocuments";

export function useAgentDocuments(id: Ref<string>, shown: Ref<boolean>) {
  const api = useAssignmentsApi();
  const { busy, failure, run } = useAct();
  const held: { data?: Ref<DocumentList | null | undefined> } = {};
  const reading = useRead(
    () => `agent-documents-${id.value}`,
    async () => (shown.value ? keepSame(held.data?.value, await api.documents(id.value)) : (held.data?.value ?? null)),
    { watch: [shown], lazy: true, server: false },
  );
  held.data = reading.data as Ref<DocumentList | null | undefined>;
  const doc = ref<DocumentRead | null>(null);
  const { editing, draft, begin, stop } = useAgentDraft();

  async function open(path: string): Promise<boolean> {
    stop();
    doc.value = null;
    if (!path) return true;
    return run(async () => { doc.value = await api.document(id.value, path); });
  }
  const edit = (on: boolean) => { if (on && doc.value) begin(doc.value.text); else stop(); };
  async function save(): Promise<boolean> {
    const open_ = doc.value;
    if (!open_ || !editing.value) return false;
    if (!(await run(async () => { doc.value = await api.editDocument(id.value, open_.path, draft.value); }))) return false;
    stop();
    await reading.refresh();
    return true;
  }
  return { list: reading.data, doc, editing, draft, busy, failure, open, edit, save };
}
