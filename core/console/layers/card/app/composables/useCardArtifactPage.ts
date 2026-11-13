// A version's page of an artifact type: the card (read again and again, as its own page reads it), the type's shelf, the version asked
// for (`n`), the file of it that is shown (`?f=`, else the first), the text of that file when it is text, and its trail (`crumbs`, which the page gives the header). The page
// orchestrates through here; `ArtifactPage` draws.
export function useCardArtifactPage(id: Ref<string>, type: Ref<string>, n: Ref<number>) {
  const route = useRoute();
  const card = useCard(id);
  const { data } = card;
  const shelf = computed(() => data.value?.groups.flatMap((g) => g.types).find((t) => t.type === type.value));
  const version = computed(() => shelf.value?.versions.find((v) => v.n === n.value));
  /** An older version says so; it is still whole. */
  const latest = computed(() => !!version.value && version.value.n === shelf.value?.versions.at(-1)?.n);
  const deposit = computed(() => {
    const f = Number(route.query.f);
    return version.value?.deposits.find((d) => d.id === f) ?? version.value?.deposits[0];
  });
  /** Shows another file of the version; the address keeps it. */
  const select = (file: number) => navigateTo({ query: { ...route.query, f: String(file) } }, { replace: true });
  const texts = useCardTexts(() => id.value, () => (deposit.value && !deposit.value.pruned && shelf.value?.form !== "link" ? [deposit.value] : []));
  const crumbs = computed(() => (data.value ? cardArtifactCrumbs(data.value.card, data.value.board_name, type.value, shelf.value?.label ?? type.value, n.value) : undefined));
  /** Where « Retour » leads: the card, on the tab of the type (the same place the command `up` leads to). */
  const back = computed(() => parentPath(crumbs.value ?? []) ?? undefined);
  return { back, data: card.data, error: card.error, ready: card.ready, shelf, version, latest, deposit, select, texts, crumbs };
}
