export function useFixtureThing(id: () => string) {
  const { data: thing, refresh } = useAsyncData(() => `fixture-thing-${id()}`, () => $fetch<{ label: string }>(`/x/${id()}`));
  async function ping() {
    await $fetch(`/x/${id()}/ping`, { method: "POST" });
    await refresh();
  }
  return { thing, ping };
}
