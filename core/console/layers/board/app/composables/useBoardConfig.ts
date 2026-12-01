import type { BoardMode } from "../utils/boardSettings";

// A board's configuration: its read (light, read again and again, with the sessions it owns and its clone), its file (read when the
// page opens, after a save, when the active definition changes and when the Director asks: never on every tick), the draft of its
// definition, the form of an issue group, and its acts (save the definition, speak to its steward, designate the path of its clone,
// set or remove an issue group), and the draft's workflow: the graph the Board brick reads in it (asked again a moment after the draft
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

  // The places of the active definition (never the draft's): what says which setting is written, and where, so that a link into the file
  // only exists for what the file says. Asked of the brick once, on the server too, and again when the definition changes.
  const definition = computed(() => data.value?.definition ?? null);
  const tongue = useTongue();
  const placed = useAsyncData(
    () => `board-places-${id.value}`,   // not the definition's: it is not known yet when the server first asks, and the client's key must be the server's
    async () => {
      await detail.ready;   // the definition is read first, on the server as in the browser
      if (definition.value === null) return { places: null, problem: "" };
      try { return { places: (await api.check(definition.value)).places, problem: "" }; }
      catch (e) { return { places: null, problem: errorText(e, tongue.value) }; }
    },
    { watch: [definition] },
  );
  const places = computed<Record<string, number> | null>(() => placed.data.value?.places ?? null);
  const placesProblem = computed(() => placed.data.value?.problem ?? "");

  // The definition's draft: the text to edit, taken from the file; it follows the file read again while it is not edited.
  const source = computed(() => (data.value && file.value ? boardDraft(data.value.definition, file.value) : null));
  const draft = ref("");
  const dirty = computed(() => source.value !== null && draft.value !== source.value);
  /** The file changed while the draft was being edited: the draft was kept, and saving it would overwrite that change. */
  const stale = ref(false);
  watch(source, (now, before) => {
    if (now === null) return;
    const next = boardNextDraft(draft.value, before ?? null, now);
    draft.value = next.draft;
    stale.value = stale.value && next.draft !== now ? true : next.stale;
  }, { immediate: true });
  watch(dirty, (d) => { if (!d) stale.value = false; });
  /** A link "in the file" may be shown: the editor holds the active definition itself, read, and the file is not one waiting to be adopted. */
  const linked = computed(() => places.value !== null && draft.value === definition.value && file.value?.status !== "changed");
  const reset = () => { if (source.value !== null) draft.value = source.value; stale.value = false; };
  /** The file taken back over a draft that went stale: the draft is the file, and the workflow is drawn again (the draft's watcher asks the check). */
  const resume = reset;

  // The draft's workflow, asked of the brick once the typing pauses; an answer that comes after a newer ask is dropped.
  const checking = useAct();
  const flow = ref<BoardFlow | null>(null);
  const selected = ref("");
  const lit = ref("");   // the agent chosen in the band (`DIRECTOR` for the Director): the states it stands on stay lit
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
    return checking.run(async () => { const c = await api.check(text); if (mine === turn) { flow.value = c.workflow; if (lit.value && !flowLit(c.workflow, lit.value)?.size) lit.value = ""; } });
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
  const reveal = (line: number) => { if (line) { cursor.value = { line, at: Date.now() }; void setMode("file"); } };

  // The page's two modes, in the address (`?vue=fichier`): the view by default, the file (its editor alone) when asked, and when a line is to be shown.
  const route = useRoute();
  const router = useRouter();
  const mode = computed<BoardMode>(() => (route.query.vue === "fichier" ? "file" : "view"));
  const setMode = async (to: BoardMode) => {
    const { vue: _, ...rest } = route.query;
    await router.replace({ query: to === "file" ? { ...rest, vue: "fichier" } : rest });
  };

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
  // The draft is taken from the file here too, for the server's watchers never run again: it renders as the client's first render does.
  const ready = Promise.all([detail.ready, filed, placed]).then(() => { if (draft.value === "" && source.value !== null) draft.value = source.value; });
  return { stale, resume, mode, setMode, places, placesProblem, linked, flow, flowProblem: checking.failure, selected, lit, flowType, zonesFolded, foldZone, cursor, reveal, ready, refresh: detail.refresh, data, error, file, reread, draft, dirty, reset, message, files, editing, telling, save, tell, paths, cloning, designate, grouping, groupForm, setGroup, removeGroup };
}
