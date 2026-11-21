// The Extensions page's read and its act (ADR 0057): the extensions the instance declares and how each loaded (GET /instance/extensions,
// as at its start: a change of debussy.toml shows after a restart), and « Discuter »: a session of the instance on them, or on one,
// told how they are declared and their state; the page then opens that session, where the Director talks to the agent. The console
// never writes debussy.toml: the agent does.
export function useInstanceExtensions() {
  const api = useInstanceApi();
  const asyncData = useAsyncData("instance-extensions", () => api.extensions());
  const { data: extensions, refresh } = asyncData;
  const talking = ref<string | null | undefined>(undefined);   // whom the composer is open for: an extension's name, null the extensions in general, undefined none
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
