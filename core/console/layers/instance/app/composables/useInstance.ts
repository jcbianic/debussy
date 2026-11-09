// The instance that runs (read once, shared under the key "instance": the page and the navigation entry both read it), and its
// updates (useInstanceUpdate).
export function useInstance() {
  const api = useInstanceApi();
  const asyncData = useAsyncData("instance", () => api.about());
  const { data: about, error } = asyncData;
  /** To await in `<script setup>` so that the first read is done on the server. */
  const ready = asyncData.then(() => undefined);

  return { ready, about, error, ...useInstanceUpdate() };
}
