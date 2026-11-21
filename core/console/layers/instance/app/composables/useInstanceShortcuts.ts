// The console's shortcuts the instance chooses (ADR 0031), under the key "instance-shortcuts": the layout binds the keymap with them and
// reads them again on each navigation (`follow`: a session of the instance may have edited the file; they apply without a restart), the
// Raccourcis page shows them. Its acts: write the Director's choice, or open a session of the instance to edit them, told their grammar
// and the console's commands (the page then opens that session).
export function useInstanceShortcuts(o: { follow?: boolean } = {}) {
  const api = useInstanceApi();
  const asyncData = useAsyncData("instance-shortcuts", () => api.shortcuts());
  const { data: shortcuts, refresh } = asyncData;
  if (o.follow) {
    const route = useRoute();
    watch(() => route.path, () => { void refresh(); });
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
