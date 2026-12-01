// The composable of test/fixtures/ThingRegion.vue: the read and the act, which a region does not write itself.
export function useFixtureThing(id: () => string) {
  const { data: thing, refresh } = useAsyncData(() => `fixture-thing-${id()}`, () => $fetch<{ label: string }>(`/x/${id()}`));
  async function ping() {
    await $fetch(`/x/${id()}/ping`, { method: "POST" });
    await refresh();
  }
  return { thing, ping };
}
