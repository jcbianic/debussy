// the console never writes debussy.toml
export function useInstanceExtensions() {
  const api = useInstanceApi();
  const tongue = useTongue();
  const asyncData = useRead(...readOf(instanceReads(api).extensions()));
  const { data: extensions, error, refresh } = asyncData;
  const unreadable = computed(() => (error.value ? errorText(error.value, tongue.value) : ""));
  const talking = ref<string | null | undefined>(undefined);
  const draft = ref("");
  const files = ref<File[]>([]);
  const asking = useAct();
  const open = (name: string | null) => { talking.value = name; draft.value = ""; files.value = []; };
  const close = () => { talking.value = undefined; };
  const lead = useLead();
  const ask = () => asking.run(async () => {
    const go = lead();
    const t = await api.startExtensions(draft.value, talking.value ?? null, await Promise.all(files.value.map(toUpload)));
    draft.value = ""; files.value = [];
    talking.value = undefined;
    await go(sessionPath({ id: t.session }));
  });

  /** To await in `<script setup>` so that the first read is done on the server. */
  const ready = asyncData.then(() => undefined);
  return { ready, extensions, unreadable, refresh, talking, draft, files, open, close, ask, asking: asking.busy, askFailure: asking.failure };
}
