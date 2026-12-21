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
