// A board's configuration: its read (light, read again and again, with the sessions it owns and its clone), its file (read when the
// page opens, after a save, when the active definition changes and when the Director asks: never on every tick), the draft of its
// definition, the form of an issue group, and its acts (save the definition, speak to its master, designate the path of its clone, make
// it, set or remove an issue group), and the draft's workflow: the graph the Board brick reads in it (asked again a moment after the draft
// stops changing; a draft that does not read keeps the last graph and says why), with what is selected in it and which of its zones are drawn as one box. The board's
// configuration page speaks to the gateway only through here.
export function useBoardConfig(id: Ref<string>) {
  const api = useBoardsApi();
  const detail = usePolledRead(() => `board-${id.value}`, () => api.detail(id.value), { watch: [id] });
  const { data, error, refresh } = detail;

  const filed = useAsyncData(() => `board-file-${id.value}`, () => api.file(id.value), { watch: [id] });
  const file = computed(() => filed.data.value ?? null);
  /** The file read again: what the Director asks, after an edit by hand or by a session. */
  const reread = () => filed.refresh();
  // An active definition that changes (an edit, the engine's pass adopting the file) changes what the file is beside it.
  watch(() => data.value?.definition, (now, before) => { if (before !== undefined && now !== before) void reread(); });

  // The definition's draft: the text to edit, taken from the file; it follows the file read again while it is not edited.
  const source = computed(() => (data.value && file.value ? boardDraft(data.value.definition, file.value) : null));
  const draft = ref("");
  const dirty = computed(() => source.value !== null && draft.value !== source.value);
  watch(source, (now, before) => { if (now !== null) draft.value = boardNextDraft(draft.value, before ?? null, now); }, { immediate: true });
  const reset = () => { if (source.value !== null) draft.value = source.value; };

  // The draft's workflow, asked of the brick once the typing pauses; an answer that comes after a newer ask is dropped.
  const checking = useAct();
  const flow = ref<BoardFlow | null>(null);
  const selected = ref("");
  const flowType = ref("");
  const zonesFolded = ref<string[]>([]);   // the workflow's zones drawn as one box (column ids): none by default
  /** Folds a zone, or opens it again; folding lets go of what it hid (a state in it, a link that touches it) in `selected`. */
  const foldZone = (stage: string) => {
    if (zonesFolded.value.includes(stage)) { zonesFolded.value = zonesFolded.value.filter((x) => x !== stage); return; }
    zonesFolded.value = [...zonesFolded.value, stage];
    const inside = flow.value?.stages.find((g) => g.id === stage)?.states ?? [];
    if (selected.value.split(">").some((s) => inside.includes(s))) selected.value = "";
  };
  const cursor = ref<{ line: number; at: number } | null>(null);
  let turn = 0;
  const readFlow = (text: string) => {
    const mine = ++turn;
    return checking.run(async () => { const c = await api.check(text); if (mine === turn) flow.value = c.workflow; });
  };
  let timer: ReturnType<typeof setTimeout> | undefined;
  watch(draft, (text, before) => {
    clearTimeout(timer);
    if (!text || import.meta.server) return;   // asked from the browser: the server draws no graph
    if (!before) void readFlow(text);   // the draft just read from the file: at once
    else timer = setTimeout(() => void readFlow(text), 400);
  }, { immediate: true });   // the draft may already be there: the first read takes it from the file at once
  onScopeDispose(() => clearTimeout(timer));
  /** The editor's cursor goes to a line of the draft (`at` tells two asks for one line apart). */
  const reveal = (line: number) => { if (line) cursor.value = { line, at: Date.now() }; };

  const editing = useAct();
  const telling = useAct();
  const message = ref("");
  const files = ref<File[]>([]);
  const cloning = useAct();
  const paths = ref<Record<string, string>>({});   // what is typed to designate, by repository
  const designate = (repository: string) => cloning.run(async () => {
    await api.designate(id.value, (paths.value[repository] ?? "").trim(), repository);
    paths.value = { ...paths.value, [repository]: "" };
    await refresh();
  });
  const clone = (repository: string) => cloning.run(async () => { await api.clone(id.value, repository); await refresh(); });
  const save = () => editing.run(async () => { await api.edit(id.value, draft.value); await Promise.all([refresh(), reread()]); reset(); });
  const tell = (talk?: BoardTalk) => telling.run(async () => {
    await api.tell(id.value, message.value, talk, await Promise.all(files.value.map(toUpload)));
    message.value = ""; files.value = [];
    await refresh();
  });
  const grouping = useAct();
  const groupForm = ref(emptyBoardGroup());
  /** The form's group set (a new one, or the one its id names changed); the form empties. */
  const setGroup = () => grouping.run(async () => { await api.group(id.value, groupForm.value); groupForm.value = emptyBoardGroup(); await refresh(); });
  const removeGroup = (group: string) => grouping.run(async () => { await api.ungroup(id.value, group); await refresh(); });

  /** To await in `<script setup>` so that the first read is done on the server. */
  const ready = Promise.all([detail.ready, filed]).then(() => undefined);
  return { flow, flowProblem: checking.failure, selected, flowType, zonesFolded, foldZone, cursor, reveal, ready, refresh: detail.refresh, data, error, file, reread, draft, dirty, reset, message, files, editing, telling, save, tell, paths, cloning, designate, clone, grouping, groupForm, setGroup, removeGroup };
}
