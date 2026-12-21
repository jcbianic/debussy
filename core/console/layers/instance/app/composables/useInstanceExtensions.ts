// the console never writes debussy.toml
export function useInstanceExtensions() {
  const api = useInstanceApi();
  const asyncData = useRead("instance-extensions", () => api.extensions());
  const { data: extensions, refresh } = asyncData;
  const talking = ref<string | null | undefined>(undefined);
  const draft = ref("");
  const files = ref<File[]>([]);
  const asking = useAct();
  const open = (name: string | null) => { talking.value = name; draft.value = ""; files.value = []; };
  const close = () => { talking.value = undefined; };
  const ask = () => asking.run(async () => {
    const t = await api.startExtensions(draft.value, talking.value ?? null, await Promise.all(files.value.map(toUpload)));
    draft.value = ""; files.value = [];
    talking.value = undefined;
    await navigateTo(sessionPath({ id: t.session }));
  });

  /** To await in `<script setup>` so that the first read is done on the server. */
  const ready = asyncData.then(() => undefined);
  return { ready, extensions, refresh, talking, draft, files, open, close, ask, asking: asking.busy, askFailure: asking.failure };
}
