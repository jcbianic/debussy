export function useInstanceShortcuts(o: { follow?: boolean } = {}) {
  const api = useInstanceApi();
  const asyncData = useRead("instance-shortcuts", () => api.shortcuts());
  const { data: shortcuts, refresh, status } = asyncData;
  if (o.follow) {
    const route = useRoute();
    watch(() => route.path, () => { if (status.value !== "pending") void refresh(); });   // the one under way says the file as it is: dropped for another, a first page left at once kept the default keys longer
  }
  const saving = useAct();
  const save = (chosen: Record<string, string[]>) => saving.run(async () => { shortcuts.value = await api.setShortcuts(chosen); });
  const draft = ref("");
  const files = ref<File[]>([]);
  const asking = useAct();
  const ask = (commands: InstanceConsoleCommand[]) => asking.run(async () => {
    const t = await api.startShortcuts(draft.value, commands, await Promise.all(files.value.map(toUpload)));
    draft.value = ""; files.value = [];
    await navigateTo(sessionPath({ id: t.session }));
  });

  /** To await in `<script setup>` so that the first read is done on the server. */
  const ready = asyncData.then(() => undefined);
  return { ready, shortcuts, refresh, save, saving: saving.busy, saveFailure: saving.failure, draft, files, ask, asking: asking.busy, askFailure: asking.failure };
}
