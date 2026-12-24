// a read of debussy.toml, made as the page opens (the file may change between two visits), never polled
export function useInstanceArtifacts() {
  const api = useInstanceApi();
  const tongue = useTongue();
  const asyncData = useRead(...readOf(instanceReads(api).artifacts()));
  const problem = computed(() => (asyncData.error.value ? errorText(asyncData.error.value, tongue.value) : asyncData.data.value?.problem ?? ""));
  /** To await in `<script setup>` so that the first read is done on the server. */
  const ready = asyncData.then(() => undefined);
  return { ready, artifacts: asyncData.data, problem };
}
