// What the board's address says of its clone (`?repository=`, and `?q=`, the board's own search, which filters the branches), and the way to choose
// another repository: the address changes and keeps the rest of it (the view, the search).
export function useCardCloneAddress() {
  const route = useRoute();
  const router = useRouter();
  const first = (v: unknown) => String((Array.isArray(v) ? v[0] : v) ?? "");
  return {
    repository: computed(() => first(route.query.repository)),
    query: computed(() => first(route.query.q)),
    choose: (repository: string) => router.replace({ query: { ...route.query, repository } }),
  };
}
