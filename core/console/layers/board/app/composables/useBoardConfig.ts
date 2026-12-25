import type { BoardMode } from "../utils/boardSettings";

export function useBoardConfig(id: Ref<string>) {
  const api = useBoardsApi();
  const detail = usePolledRead(() => `board-${id.value}`, () => api.detail(id.value), { watch: [id] });
  const { data, error, refresh } = detail;

  const filed = useRead(() => `board-file-${id.value}`, () => api.file(id.value), { watch: [id] });
  const file = computed(() => filed.data.value ?? null);
  const reread = () => filed.refresh();

  // What the active definition checks to (never the draft): its places, which say which setting is written, and where, so that a link into the file
  // only exists for what the file says, and its workflow. Asked of the brick once, on the server too, and again when the definition changes.
  const definition = computed(() => data.value?.definition ?? null);
  const tongue = useTongue();
  const checked = useRead(
    () => `board-places-${id.value}`,   // not the definition's: it is not known yet when the server first asks, and the client's key must be the server's
    async () => { await detail.ready; return definition.value === null ? null : await api.check(definition.value); },
  );
  watch(definition, (_, before) => {   // the first one, those reads wait for: it changed nothing, but for a check that had none to read
    if (before !== null) void reread();
    if (before !== null || checked.data.value === null) void checked.refresh();
  });
  const places = computed<Record<string, number> | null>(() => checked.data.value?.places ?? null);
  const placesProblem = computed(() => (checked.error.value ? errorText(checked.error.value, tongue.value) : ""));

  const source = computed(() => (data.value && file.value ? boardDraft(data.value.definition, file.value) : null));
  const draft = ref("");
  const dirty = computed(() => source.value !== null && draft.value !== source.value);
  const stale = ref(false);
  watch(source, (now, before) => {
    if (now === null) return;
    const next = boardNextDraft(draft.value, before ?? null, now);
    draft.value = next.draft;
    stale.value = stale.value && next.draft !== now ? true : next.stale;
  }, { immediate: true });
  watch(dirty, (d) => { if (!d) stale.value = false; });
  const linked = computed(() => places.value !== null && draft.value === definition.value && file.value?.status !== "changed");
  const reset = () => { if (source.value !== null) draft.value = source.value; stale.value = false; };
  /** The file taken back over a draft that went stale: the draft is the file, and the workflow is drawn again (the draft's watcher asks the check). */
  const resume = reset;

  const checking = useAct();
  const flow = ref<BoardFlow | null>(null);
  const selected = ref("");
  const lit = ref("");
  const flowType = ref("");
  const zonesFolded = ref<string[]>([]);
  const foldZone = (stage: string) => {
    if (zonesFolded.value.includes(stage)) { zonesFolded.value = zonesFolded.value.filter((x) => x !== stage); return; }
    zonesFolded.value = [...zonesFolded.value, stage];
    const inside = flow.value?.stages.find((g) => g.id === stage)?.states ?? [];
    if (selected.value.split(">").some((s) => inside.includes(s))) selected.value = "";
  };
  const cursor = ref<{ line: number; at: number } | null>(null);
  const drawFlow = (workflow: BoardFlow) => { flow.value = workflow; if (lit.value && !flowLit(workflow, lit.value)?.size) lit.value = ""; };
  let turn = 0;
  const readFlow = (text: string) => {
    const mine = ++turn;
    return checking.run(async () => { const c = await api.check(text); if (mine === turn) drawFlow(c.workflow); });
  };
  /** The active definition's workflow is what its check says, read again or not: the server draws the page with it, and nothing more is asked. */
  const opened = () => { const said = draft.value === definition.value && checked.data.value?.workflow; if (said) drawFlow(said); return !!flow.value; };
  watch(checked.data, opened);
  let timer: ReturnType<typeof setTimeout> | undefined;
  watch(draft, (text, before) => {
    clearTimeout(timer);
    if (!text || import.meta.server) return;
    if (before) timer = setTimeout(() => void readFlow(text), 400);
    else if (!opened()) void checked.then(() => { if (!opened()) void readFlow(text); });   // the draft just read from the file: at once
  }, { immediate: true });
  onScopeDispose(() => clearTimeout(timer));
  const reveal = (line: number) => { if (line) { cursor.value = { line, at: Date.now() }; void setMode("file"); } };

  const route = useRoute();
  const router = useRouter();
  const mode = computed<BoardMode>(() => (route.query.vue === "fichier" ? "file" : route.query.vue === "versions" ? "versions" : "view"));
  const setMode = async (to: BoardMode) => {
    const { vue: _, ...rest } = route.query;
    await router.replace({ query: to === "view" ? rest : { ...rest, vue: to === "file" ? "fichier" : "versions" } });
  };

  const editing = useAct();
  const cloning = useAct();
  const paths = ref<Record<string, string>>({});
  const designate = (repository: string) => cloning.run(async () => {
    await api.designate(id.value, (paths.value[repository] ?? "").trim(), repository);
    paths.value = { ...paths.value, [repository]: "" };
    await refresh();
  });
  const save = () => editing.run(async () => { await api.edit(id.value, draft.value); await Promise.all([refresh(), reread()]); reset(); });
  const tell = async (text: string, files: File[], talk?: BoardTalk) => {
    await api.tell(id.value, text, talk, await Promise.all(files.map(toUpload)));
    await refresh();
  };
  const grouping = useAct();
  const groupForm = ref(emptyBoardGroup());
  const setGroup = () => grouping.run(async () => { await api.group(id.value, groupForm.value); groupForm.value = emptyBoardGroup(); await refresh(); });
  const removeGroup = (group: string) => grouping.run(async () => { await api.ungroup(id.value, group); await refresh(); });

  /** To await in `<script setup>` so that the first read is done on the server. */
  // The draft is taken from the file here too, for the server's watchers never run again: it renders as the client's first render does.
  const ready = Promise.all([detail.ready, filed, checked]).then(() => { if (draft.value === "" && source.value !== null) draft.value = source.value; opened(); });
  return { stale, resume, mode, setMode, places, placesProblem, linked, flow, flowProblem: checking.failure, selected, lit, flowType, zonesFolded, foldZone, cursor, reveal, ready, refresh: detail.refresh, data, error, file, reread, draft, dirty, reset, editing, save, tell, paths, cloning, designate, grouping, groupForm, setGroup, removeGroup };
}
