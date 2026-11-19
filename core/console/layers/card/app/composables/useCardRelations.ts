// A card's relations as the Relations view draws them: the brick's read of who worked on it and what they said (the registry alone, so
// cheap enough to poll), read once its view is the one shown, again every tick while a party runs, and again when the card says its
// orchestrator's runs changed (`moved`, the trigger of `useCardTalk`): a delegate born while it is watched appears without a reload.
/** `id`: the card; `open`: whether the Relations view is the one shown; `moved`: what changes when its orchestrator's runs do. */
export function useCardRelations(id: () => string, open: () => boolean, moved: () => string | null | undefined) {
  const api = useCardsApi();
  const shown = computed(() => (open() ? id() : ""));
  const read = usePolledRead(() => `card-relations-${shown.value}`, () => (shown.value ? api.relations(shown.value) : Promise.resolve(null)), {
    watch: [shown], when: (r) => cardRelationsRunning(r),
  });
  watch(moved, (now, before) => { if (shown.value && changed(before, now)) void read.refresh(); });
  return { relations: computed(() => (shown.value ? read.data.value ?? null : null)), refresh: read.refresh };
}
